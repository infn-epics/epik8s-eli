"""Fills the menu with the screens of the beam image IOCs in values.yaml, and shows the one chosen.

Runs on the embedded display when it opens (nothing chosen yet) and at every choice. An IOC is taken when its devtype is
"beamimage"; each of its devices is a screen, named "<screen> SIM" when the IOC simulates (simulate: true).
Macros, all optional, so the window can be opened from anywhere with only what differs:
- SCREEN: the screen shown when the window opens, e.g. SCN06 (case does not matter; the menu label, as "SCN06 SIM" or
  "<prefix>:SCN06", works too). Not set, empty or AUTO: AUTO, the screen the beam is on. Unknown: AUTO, and the message
  says so. Each window keeps its own choice.
- CONFFILE: the YAML, relative to this display (default ../../../deploy/values.yaml).
- SIM=true: list the screens of simulating IOCs too (by default only the real ones).
- BEAMP: the prefix of the IOC whose ACTIVE:NAME AUTO follows (default LEL:BEAM).
"""
from org.csstudio.display.builder.runtime.script import ScriptUtil, PVUtil
from java.io import FileInputStream, InputStreamReader
from org.yaml.snakeyaml import Yaml
import os

PANEL = "beam-image-panel.bob"
TITLE = "Beam image: real and virtual"
AUTO = "AUTO"       # menu item: follow the screen the beam is on
CONFFILE = "../../../deploy/values.yaml"


def macro(macros, name, default=""):
    value = macros.getValue(name)
    return default if value is None else str(value).strip()


def wanted(screen, found):
    """The menu item for the SCREEN macro: AUTO when not set, empty or AUTO; None when not found."""
    if not screen or screen.upper() == AUTO:
        return AUTO
    key = screen.upper()
    for name, m in found:                       # the menu label
        if name.upper() == key:
            return name
    for name, m in found:                       # the screen's own name: the real one first, as listed
        if m["S"].upper() == key:
            return name
    return None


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
            screen = str(device.get("name"))
            label = screen + (" SIM" if ioc.get("simulate") else "")       # in the menu only: S is the screen's name
            found.append((label, {"P": str(prefix), "S": screen, "U": "mm" if device.get("um_per_px") else "px",
                                  "SPEC": "true" if device.get("spectrometer") else "false"}))
    names = [n for n, _ in found]
    # the same name in two IOCs: show the prefix too
    return [(n if names.count(n) == 1 else m["P"] + ":" + n, m) for n, m in found]


def main():
    macros = widget.getEffectiveMacros()
    model = widget.getDisplayModel()
    here = os.path.dirname(model.getUserData(model.USER_DATA_INPUT_FILE))
    path = os.path.normpath(os.path.join(here, macro(macros, "CONFFILE") or CONFFILE))
    message = ScriptUtil.findWidgetByName(widget, "Message")
    title = ScriptUtil.findWidgetByName(widget, "Title")
    if not os.path.exists(path):
        message.setPropertyValue("text", "Configuration not found: " + path)
        return
    found = screens(path, macro(macros, "SIM").lower() == "true")
    if not found:
        message.setPropertyValue("text", "No beam image IOC (devtype beamimage) in " + path)
        return
    names = [n for n, _ in found]
    chosen = PVUtil.getString(pvs[0])
    if chosen != AUTO and chosen not in names:
        ScriptUtil.findWidgetByName(widget, "Screen").setItems([AUTO] + names)
        first = wanted(macro(macros, "SCREEN"), found)
        if first is None:
            widget.setUserData("beam_image_unknown", macro(macros, "SCREEN"))
        chosen = first or AUTO
        pvs[0].write(chosen)    # the menu shows it; go on here: the write does not always run this script again
    unknown = widget.getUserData("beam_image_unknown")
    note = ("SCREEN=" + unknown + " is not in the list: AUTO") if unknown and chosen == AUTO else ""
    if chosen == AUTO:      # the screen the IOC sees the beam on (ACTIVE:NAME, second PV of this script)
        source = pvs[1].getName().split("://")[-1]                 # <BEAMP>:ACTIVE:NAME
        prefix = source[:-len(":ACTIVE:NAME")]
        active = PVUtil.getString(pvs[1]) if pvs[1].read() is not None else ""
        real = [(n, m) for n, m in found if m["S"] == active and m["P"] == prefix]
        if not real:
            message.setPropertyValue("text", (note + "; " if note else "") + "AUTO: waiting for " + source)
            return
        name, chosen_macros = real[0]
        message.setPropertyValue("text", note)
        title.setPropertyValue("text", TITLE + " - " + name + " (AUTO" +
                               ("; no screen " + unknown + ")" if note else ")"))
    else:
        chosen_macros = dict(found)[chosen]
        widget.setUserData("beam_image_unknown", "")    # not None: Phoebus refuses null user data
        message.setPropertyValue("text", "")
        title.setPropertyValue("text", TITLE)
    key = chosen + "|" + chosen_macros["P"] + ":" + chosen_macros["S"]
    if widget.getUserData("beam_image_shown") == key:      # ACTIVE:NAME updated, same screen: nothing to reload
        return
    widget.setUserData("beam_image_shown", key)
    widget.setPropertyValue("file", "")
    for k, value in chosen_macros.items():
        widget.getPropertyValue("macros").add(k, value)
    widget.setPropertyValue("file", PANEL)

main()
