"""Runs the real conditioning script against simulated pumps and LLRF, on a simulated clock."""

import json
import os
import sys
import types
from pathlib import Path

import jinja2

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "eli_rf_conditioning_softIOC.py"
P, LLRF = "X:", "LLRF"


class Finished(BaseException):
    pass


class Reading(float):
    """What caget gives with FORMAT_TIME."""
    def __new__(cls, value, severity=0, timestamp=0.0):
        self = super().__new__(cls, value)
        self.severity, self.timestamp, self.ok = severity, timestamp, True
        return self


class Pv:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        if isinstance(value, str) and len(value) > 39:
            raise ValueError("an EPICS string holds 39 characters: " + value)
        self.value = value


def run(tmp_path, pumps, duration, script=SCRIPT, setup=None):
    """pumps: {name: f(t) -> Reading or None}, threshold 1e-7. Returns the [(time, 0 or 1)] written to
    the LLRF's RF switch, and the script's PVs."""
    template = jinja2.Template((HERE.parent / "eli_rf_conditioning.json.j2").read_text())
    conf = tmp_path / "conf.json"
    conf.write_text(template.render(
        iocprefix="RF", llrf_prefix=LLRF, feedback_ch=3, init_counter_intlk=5, init_intlk_hyst=0.95,
        init_raise_wait=1, init_raise_step=50, init_source_sel=0, init_mask_percent=30, init_offset_curs_us=1,
        init_duration_curs_us=1, pump=[{"name": n, "prefix": P, "suffix": ":PRES_RB", "tsh": "1E-7"} for n in pumps]))
    clock = [1000.0]
    llrf = {":app:interlock:state": 0, ":vm:dsp:sp_amp:power": 1e7, ":app:rf_ctrl": "1"}
    rf, pvs = [], {}

    def caget(pv, timeout=5, format=None):
        if pv.startswith(LLRF):
            return llrf[pv[len(LLRF):]]
        reading = pumps[pv[len(P):-len(":PRES_RB")]](clock[0] - 1000.0)
        if reading is None:
            clock[0] += timeout
            raise TimeoutError(pv)
        return reading

    def caput(pv, value):
        key = pv[len(LLRF):]
        llrf[key] = float(value) if key.endswith(":power") else value
        if key == ":app:rf_ctrl":
            rf.append((round(clock[0] - 1000.0, 1), int(value)))

    def sleep(seconds):
        clock[0] += seconds
        if clock[0] - 1000.0 > duration:
            raise Finished

    def build(name, initial_value):
        pvs[name] = Pv(initial_value)
        return pvs[name]

    def spawn(function, *args):
        pvs["CONDITIONING_STATUS"].set(1)
        if setup:
            setup(pvs)
        try:
            function(*args)
        except Finished:
            pass

    builder = types.SimpleNamespace(SetDeviceName=lambda n: None, LoadDatabase=lambda: None, **{
        k: build for k in ("boolIn", "boolOut", "aIn", "aOut", "stringIn", "stringOut", "WaveformIn", "WaveformOut")})
    softioc = types.SimpleNamespace(iocInit=lambda: None, dbl=lambda: None, interactive_ioc=lambda g: None)
    catools = types.SimpleNamespace(caget=caget, caput=caput, FORMAT_TIME=1)
    fakes = {"softioc": types.SimpleNamespace(softioc=softioc, builder=builder), "cothread.catools": catools,
             "cothread": types.SimpleNamespace(Sleep=sleep, Spawn=spawn, catools=catools)}
    saved, argv = {k: sys.modules.get(k) for k in fakes}, sys.argv
    sys.modules.update(fakes)
    sys.argv = ["ioc", "-c", str(conf), "-p", os.devnull]
    try:
        source = Path(script).read_text().replace("import time\n", "", 1)
        exec(compile(source, str(script), "exec"),
             {"__name__": "__main__", "time": types.SimpleNamespace(time=lambda: clock[0])})
    finally:
        sys.argv = argv
        for k, v in saved.items():
            sys.modules.pop(k) if v is None else sys.modules.__setitem__(k, v)
    pvs["power"] = llrf[":vm:dsp:sp_amp:power"]
    return rf, pvs


def steps(*changes, period=1.0):
    """A pump read every `period` s: changes are (from time, value, severity), value None = no connection."""
    def at(t):
        tick = t // period * period
        value, severity = next((v, s) for a, v, s in reversed(changes) if tick >= a)
        return None if value is None else Reading(value, severity, tick)
    return at
