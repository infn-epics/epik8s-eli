"""Fills the menu with the screens of the beam image IOCs in values.yaml, and shows the one chosen.

Runs on the embedded display when it opens (nothing chosen yet) and at every choice. An IOC is taken when its devtype is
"beamimage"; each of its devices is a screen, named "<screen> SIM" when the IOC simulates (simulate: true).
Macros: CONFFILE, the YAML relative to this display; SCREEN, the one shown first (optional, otherwise the first of
the YAML); SIM=true to list the screens of simulating IOCs too (by default only the real ones).
"""
from org.csstudio.display.builder.runtime.script import ScriptUtil, PVUtil
from java.io import FileInputStream, InputStreamReader
from org.yaml.snakeyaml import Yaml
import os

PANEL = "beam-image-panel.bob"


def screens(path, simulated=False):
    """[(name shown, {macros of the panel})], in the order of the YAML."""
    stream = InputStreamReader(FileInputStream(path), "UTF-8")
    try:
        data = Yaml().load(stream)
    finally:
        stream.close()
    defaults = data.get("iocDefaults") or {}
    iocs = data.get("epicsConfiguration").get("iocs")
    found = []
    for ioc in (iocs.values() if hasattr(iocs, "values") else iocs):
        if ioc.get("devtype") != "beamimage" or ioc.get("disable"):
            continue
        if ioc.get("simulate") and not simulated:     # only with SIM=true: the real screens alone otherwise
            continue
        prefix = ioc.get("iocprefix") or (defaults.get("beamimage") or {}).get("iocprefix")
        for device in ioc.get("devices") or []:
            name = str(device.get("name")) + (" SIM" if ioc.get("simulate") else "")
            found.append((name, {"P": str(prefix), "S": name, "U": "mm" if device.get("um_per_px") else "px"}))
    names = [n for n, _ in found]
    # the same name in two IOCs: show the prefix too
    return [(n if names.count(n) == 1 else m["P"] + ":" + n, m) for n, m in found]


def main():
    macros = widget.getEffectiveMacros()
    model = widget.getDisplayModel()
    here = os.path.dirname(model.getUserData(model.USER_DATA_INPUT_FILE))
    path = os.path.normpath(os.path.join(here, macros.getValue("CONFFILE")))
    message = ScriptUtil.findWidgetByName(widget, "Message")
    if not os.path.exists(path):
        message.setPropertyValue("text", "Configuration not found: " + path)
        return
    found = screens(path, str(macros.getValue("SIM")).lower() == "true")
    if not found:
        message.setPropertyValue("text", "No beam image IOC (devtype beamimage) in " + path)
        return
    names = [n for n, _ in found]
    chosen = PVUtil.getString(pvs[0])
    if chosen not in names:
        ScriptUtil.findWidgetByName(widget, "Screen").setItems(names)
        first = macros.getValue("SCREEN")
        pvs[0].write(first if first in names else names[0])     # this script runs again
        return
    message.setPropertyValue("text", "")
    widget.setPropertyValue("file", "")
    for key, value in dict(found)[chosen].items():
        widget.getPropertyValue("macros").add(key, value)
    widget.setPropertyValue("file", PANEL)


main()
