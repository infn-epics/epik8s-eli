from org.csstudio.display.builder.runtime.script import ScriptUtil, PVUtil

MOTOR_PANEL = "diagnostics_panel_motor_controller.bob"
PANELS = (
    "diagnostics_panel_overview.bob",
    "diagnostics_panel_orbit.bob",
    "diagnostics_panel_ict.bob",
    "diagnostics_panel_energy.bob",
    MOTOR_PANEL,
)


def selected_motor():
    selector = ScriptUtil.findWidgetByName(widget, "Diagnostics motor selector")
    if selector is None:
        return None
    pv = ScriptUtil.getPrimaryPV(selector)
    if pv is None or pv.read() is None:
        return None
    value = PVUtil.getString(pv)
    return str(value).strip() if value else None


def open_panel(panel):
    if panel == MOTOR_PANEL:
        motor = selected_motor()
        if not motor:
            ScriptUtil.showMessageDialog(widget, "The motor selector has no value yet. Check that the motor list has loaded.")
            return
        ScriptUtil.openDisplay(widget, panel, "WINDOW", {"INITIAL_MOTOR": motor})
    else:
        ScriptUtil.openDisplay(widget, panel, "WINDOW", None)


if widget.getName() == "Open Motor Controller separately":
    open_panel(MOTOR_PANEL)
else:
    tabs = ScriptUtil.findWidgetByName(widget, "DiagTools")
    if tabs is None:
        raise RuntimeError("Diagnostics tabs were not found")
    index = int(tabs.getPropertyValue("active_tab"))
    if index < 0 or index >= len(PANELS):
        raise RuntimeError("Invalid selected Diagnostics tab: " + str(index))
    open_panel(PANELS[index])
