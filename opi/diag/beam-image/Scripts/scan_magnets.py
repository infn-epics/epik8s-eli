# The Magnet menu of the scan window: the magnets of the screen chosen, from $(P):SCAN:ELEMENTS (pvs[0]).
from org.csstudio.display.builder.runtime.script import PVUtil

names = PVUtil.getString(pvs[0]).split()
if names != widget.getUserData("scan_magnets"):
    widget.setUserData("scan_magnets", names)
    widget.setPropertyValue("items", names)
