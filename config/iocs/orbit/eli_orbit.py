"""ELI-NP linac orbit IOC: the positions of the Libera single pass BPMs as arrays, with a status for each BPM.

The Libera computes a position only when the pulse is above its ADC threshold, so without beam spe.x/spe.y keep
their last value. Here a position older than `stale` seconds is not shown as the orbit: the array holds NaN (no point
on the plot), and <BPM>:STATUS says why.

JSON: prefix, coeff (Libera nm -> units), units, stale [s], trigger (EVR event counter), bpms: name, pv, zone, s [m].
"s" comes from mad-x/eli_linac_approx.madx (measured on the drawing, good to a few tens of cm).

All Channel Access runs in cothread's own thread: cothread must not be called from threading.Thread. camonitor
reconnects by itself.
"""
import argparse
import ctypes
import json
import math
import os
import random
import time
from collections import deque

import cothread
import numpy as np
from cothread.catools import FORMAT_TIME, camonitor
from softioc import builder, softioc

NAN = float("nan")
DISCONNECTED, NO_TRIGGER, NO_DATA, NO_BEAM, ACQUIRING, SIMULATED = range(6)
STATES = (("DISCONNECTED", 3), ("NO TRIGGER", 2), ("NO DATA", 2), ("NO BEAM", 0), ("ACQUIRING", 0), ("SIMULATED", 1))
HW, RNDSIM, SINSIM = range(3)
EPICS_EPOCH_END = 631152000 + 86400  # a record never processed has the EPICS epoch (1990) as its time


class Signal:
    """One monitored PV: its last value, when it last changed and whether it is connected."""

    def __init__(self, pv, on_value=None):
        self.value, self.when, self.connected = NAN, 0.0, False
        self.on_value = on_value
        camonitor(pv, self.update, format=FORMAT_TIME, notify_disconnect=True, all_updates=True)

    def update(self, v):
        if not v.ok:
            self.connected = False
            return
        # The first value after a connection can be old: trust its own time. After that, the arrival time.
        self.when = time.time() if self.connected else min(v.timestamp, time.time())
        self.connected = True
        if self.when > EPICS_EPOCH_END:
            self.value = float(np.ravel(v)[0])
            if self.on_value:
                self.on_value(self.value)

    def age(self):
        return time.time() - self.when if self.when > EPICS_EPOCH_END else math.inf


class Bpm:
    def __init__(self, conf, orbit):
        self.name, self.orbit = conf["name"], orbit
        self.hist = {"x": deque(maxlen=10), "y": deque(maxlen=10)}
        k = orbit.coeff
        self.pos = {a: Signal(f"{conf['pv']}:spe.{a}", lambda v, a=a: self.hist[a].append(v * k)) for a in "xy"}
        self.adc = Signal(conf["pv"] + ":input:max_adc")
        self.thr = Signal(conf["pv"] + ":dsp_control:bunch_thr1")
        self.below = time.time()  # when the ADC peak was last below the threshold

        n, egu = self.name, orbit.units
        self.out = {
            "STATUS": builder.mbbIn(f"{n}:STATUS", *STATES, initial_value=DISCONNECTED),
            "X": builder.aIn(f"{n}:X", EGU=egu, PREC=3, DESC="Last position X"),
            "Y": builder.aIn(f"{n}:Y", EGU=egu, PREC=3, DESC="Last position Y"),
            "ADC": builder.aIn(f"{n}:ADC", PREC=0, DESC="ADC peak"),
            "THR": builder.aIn(f"{n}:THR", PREC=0, DESC="ADC threshold for a position"),
            "LAST": builder.stringIn(f"{n}:LAST", initial_value="never", DESC="Time of the last position"),
        }
        builder.stringIn(f"{n}:ZONE", initial_value=conf["zone"])
        builder.aIn(f"{n}:S", initial_value=conf["s"], EGU="m", PREC=2, DESC="Position along the linac (approx)")

    def connected(self):
        return self.pos["x"].connected and self.pos["y"].connected

    def status(self):
        stale = self.orbit.stale
        if not (self.adc.value >= self.thr.value):
            self.below = time.time()
        if not self.connected():
            return DISCONNECTED
        if max(self.pos["x"].age(), self.pos["y"].age()) <= stale:
            return ACQUIRING
        if self.orbit.trigger_rate() == 0:
            return NO_TRIGGER
        # The ADC peak always moves by a few counts. A signal above threshold must give positions.
        if not self.adc.connected or self.adc.age() > stale or time.time() - self.below > stale:
            return NO_DATA
        return NO_BEAM

    def last(self, axis):
        return self.pos[axis].value * self.orbit.coeff

    def publish(self, status):
        self.out["STATUS"].set(status)
        self.out["X"].set(self.last("x"))
        self.out["Y"].set(self.last("y"))
        self.out["ADC"].set(self.adc.value)
        self.out["THR"].set(self.thr.value)
        when = self.pos["x"].when
        self.out["LAST"].set(time.strftime("%d %b %Y %H:%M:%S UTC", time.gmtime(when)) if when > EPICS_EPOCH_END
                             else "never")


class Orbit:
    def __init__(self, conf):
        self.coeff, self.units, self.stale = conf["coeff"], conf["units"], conf["stale"]
        self.mode = HW
        self.counts = deque()  # (time, trigger counter) over the last seconds
        builder.SetDeviceName(conf["prefix"])
        self.trigger = Signal(conf["trigger"], lambda v: self.counts.append((time.time(), v)))
        self.bpms = [Bpm(b, self) for b in conf["bpms"]]

        n = len(self.bpms)
        builder.mbbOut("CMD", ("HW", 0), ("RNDSIM", 1), ("SINSIM", 1), initial_value=HW, on_update=self.set_mode)
        builder.aOut("HIST", initial_value=10, DRVL=1, DRVH=1000, PREC=0, on_update=self.set_history)
        self.s = np.array([b["s"] for b in conf["bpms"]], float)
        builder.WaveformIn("coord", initial_value=self.s, EGU="m")
        builder.WaveformIn("bpm", initial_value=[b["name"] for b in conf["bpms"]])
        self.arrays = {}
        # The same without the missing BPMs: Phoebus draws a vertical line at every NaN of a trace.
        self.plot = {f"{k}_s": builder.WaveformIn(f"PLOT:{k}_s", initial_value=np.zeros(n), EGU="m")
                     for k in ("live", "last", "avg")}
        for a in "xy":
            for suffix in ("", "_last", "_avg", "_std"):
                self.arrays[a + suffix] = builder.WaveformIn(a + suffix, initial_value=np.full(n, NAN), EGU=self.units)
            for k in ("live", "last", "avg", "std"):
                self.plot[k + "_" + a] = builder.WaveformIn(f"PLOT:{k}_{a}", initial_value=np.zeros(n), EGU=self.units)
            self.arrays[a + "_CONN"] = builder.WaveformIn(a + "_CONN", initial_value=np.zeros(n, np.int32))
        self.alarm = {a: builder.aIn(a + "_ALARM", initial_value=3, PREC=0) for a in "xy"}
        self.error = {a: builder.stringIn(a + "_ERROR", initial_value="starting") for a in "xy"}
        self.nacq = builder.longIn("NACQ", initial_value=0, DESC="BPMs acquiring")
        self.msg = builder.stringIn("MSG", initial_value="starting")
        self.rate = builder.aIn("TRIG_RATE", EGU="Hz", PREC=1, DESC="BPM trigger rate from the EVR")

    def set_mode(self, value):
        self.mode = value

    def set_history(self, value):
        for b in self.bpms:
            b.hist = {a: deque(h, maxlen=max(1, int(value))) for a, h in b.hist.items()}

    def trigger_rate(self):
        """Hz over the last seconds; NaN when the counter can't be read."""
        if not self.trigger.connected:
            return NAN
        now = time.time()
        while self.counts and now - self.counts[0][0] > self.stale:
            self.counts.popleft()
        if len(self.counts) < 2:
            return 0.0 if now - self.started > self.stale else NAN
        (t0, c0), (t1, c1) = self.counts[0], self.counts[-1]
        return max(0.0, (c1 - c0) / (t1 - t0)) if t1 > t0 else NAN

    def simulated(self):
        if self.mode == RNDSIM:
            return {a: [random.uniform(-5, 5) for _ in self.bpms] for a in "xy"}
        phase = time.time()
        return {a: [5 * math.sin(i + phase + shift) for i in range(len(self.bpms))] for a, shift in (("x", 0), ("y", 1.5))}

    def set_plot(self, axis, **series):
        values = {f"{k}_{a}": np.array(v[a], float) for k, v in series.items() for a in "xy"}
        ok = np.all([np.isfinite(v) for v in values.values()], axis=0)
        values[axis + "_s"] = self.s
        for name, v in values.items():
            # Clients get the full length padded with 0: repeat the last point instead, which draws nothing more.
            self.plot[name].set(np.pad(v[ok], (0, len(v) - ok.sum()), "edge") if ok.any() else np.full(len(v), NAN))

    def update(self):
        status = [b.status() for b in self.bpms]
        for b, s in zip(self.bpms, status):
            if s != ACQUIRING:
                for h in b.hist.values():
                    h.clear()
        sim = self.simulated() if self.mode != HW else None
        conn = [int(b.connected()) for b in self.bpms]
        lost = conn.count(0)
        acquiring = [s == ACQUIRING for s in status]
        live, last, avg, std = {}, {}, {}, {}
        for a in "xy":
            live[a] = sim[a] if sim else [b.last(a) if ok else NAN for b, ok in zip(self.bpms, acquiring)]
            last[a] = [b.last(a) for b in self.bpms]
            avg[a] = [np.mean(b.hist[a]) if b.hist[a] else NAN for b in self.bpms]
            std[a] = [np.std(b.hist[a]) if b.hist[a] else NAN for b in self.bpms]
        self.set_plot("live", live=live)
        self.set_plot("last", last=last)
        self.set_plot("avg", avg=avg, std=std)
        for a in "xy":
            for suffix, values in (("", live), ("_last", last), ("_avg", avg), ("_std", std)):
                self.arrays[a + suffix].set(np.array(values[a], float))
            self.arrays[a + "_CONN"].set(np.array(conn, np.int32))
            self.alarm[a].set(3 if lost == len(conn) else 2 if lost else 0)
            self.error[a].set(f"{lost} BPMs disconnected" if lost else "All connected")
        for b, s in zip(self.bpms, status):
            b.publish(SIMULATED if sim else s)
        n = status.count(ACQUIRING)
        self.nacq.set(n)
        self.msg.set("SIMULATION: not real data" if sim else f"{n} of {len(status)} BPMs acquiring")
        self.rate.set(self.trigger_rate())

    def run(self):
        self.started = time.time()
        while True:
            try:
                self.update()
            except Exception as e:  # keep publishing: one bad value must not freeze the orbit
                print("update failed:", repr(e), flush=True)
            cothread.Sleep(0.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-c", "--conf", required=True)
    parser.add_argument("-p", "--pvout", default="pvlist.txt", help="where to write the list of PVs")
    args = parser.parse_args()
    with open(args.conf) as f:
        orbit = Orbit(json.load(f))
    builder.LoadDatabase()
    softioc.iocInit()
    softioc.dbl()
    ctypes.CDLL(None).fflush(None)
    with open(args.pvout, "w") as f:
        saved = os.dup(1)
        os.dup2(f.fileno(), 1)
        softioc.dbl()
        ctypes.CDLL(None).fflush(None)  # dbl prints from C: empty its buffer into the file
        os.dup2(saved, 1)
        os.close(saved)
    cothread.Spawn(orbit.run)
    cothread.WaitForQuit()
