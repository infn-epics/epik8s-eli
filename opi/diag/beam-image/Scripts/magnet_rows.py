"""Fills the Magnets group with one magnet-row.bob per magnet in ELEM:JSON of the screen shown.

Attached to the group, triggered by $(P):$(S):ELEM:JSON. Rebuilds the rows only when the list changes (an IOC restart
with another configuration), not at every update. The step of the setpoint comes from the type of magnet, unless the
magnet has its own "step" in values.yaml; "min" and "max" there limit the setpoint, otherwise the power supply's own.
"""
from org.csstudio.display.builder.runtime.script import PVUtil, ScriptUtil
from org.csstudio.display.builder.model import WidgetFactory
from org.yaml.snakeyaml import Yaml     # JSON is YAML: no json module needed in Jython

ROW = "magnet-row.bob"
ROW_HEIGHT = 31
STEPS = {"hcor": 0.05, "vcor": 0.05, "cor": 0.05, "quad": 0.2, "sol": 0.5, "dip": 0.1}


def number(text):
    """A limit as text a macro can take: no exponent, no trailing .0 when whole."""
    value = float(text)
    return str(int(value)) if value == int(value) else repr(value)


def row(index, element, width, panel):
    embedded = WidgetFactory.getInstance().getWidgetDescriptor("embedded").createWidget()
    embedded.setPropertyValue("name", "Magnet " + element["name"])
    embedded.setPropertyValue("x", 0)
    embedded.setPropertyValue("y", index * ROW_HEIGHT)
    embedded.setPropertyValue("width", width)
    embedded.setPropertyValue("height", ROW_HEIGHT - 1)
    kind = str(element.get("type") or "other")
    macros = {"N": element["name"], "M": element["pv"], "T": kind,
              "STEP": str(element.get("step") or STEPS.get(kind, 0.1)),
              "P": panel.getValue("P"), "S": panel.getValue("S")}
    low, high = element.get("min"), element.get("max")
    if low is not None or high is not None:
        macros["PVLIMITS"] = "false"
        macros["MIN"] = number(low) if low is not None else "-1000000"
        macros["MAX"] = number(high) if high is not None else "1000000"
        macros["LIMITS"] = "%s .. %s from values.yaml" % ("" if low is None else low, "" if high is None else high)
    for key, value in macros.items():
        embedded.getPropertyValue("macros").add(key, value)
    embedded.setPropertyValue("file", ROW)
    return embedded


def main():
    text = PVUtil.getString(pvs[0])
    if text == widget.getUserData("elements"):
        return
    widget.setUserData("elements", text)
    children = widget.runtimeChildren()
    for child in list(children.getValue()):
        children.removeChild(child)
    message = ScriptUtil.findWidgetByName(widget, "Magnets message")
    try:
        elements = list(Yaml().load(text)) if text else None
    except Exception:
        elements = None
    if elements is None:
        message.setPropertyValue("text", "Magnets: the IOC does not answer")
        return
    if len(elements) == 0:
        message.setPropertyValue("text", "No magnet listed for this screen: add elements in values.yaml")
        return
    message.setPropertyValue("text", "")
    room = int((widget.getPropertyValue("height") - 4) / ROW_HEIGHT)
    if len(elements) > room:
        message.setPropertyValue("text", "Only the first %d of %d magnets fit here" % (room, len(elements)))
    panel = widget.getEffectiveMacros()
    for index, element in enumerate(elements[:room]):    # a Python list: Java lists don't slice
        children.addChild(row(index, element, widget.getPropertyValue("width") - 4, panel))


main()
