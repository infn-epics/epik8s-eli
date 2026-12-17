from javafx.animation import PauseTransition
from javafx.application import Platform
from javafx.scene import Parent
from javafx.scene.control import TabPane
from javafx.stage import Window
from javafx.util import Duration
from org.csstudio.display.builder.runtime.script import ScriptUtil

DIAGNOSTICS_TABS = ("Overview", "Orbit", "ICT", "Energy", "Motor Controller")


def style_tabs(node):
    if isinstance(node, TabPane):
        tabs = list(node.getTabs())
        if tuple(tab.getText() for tab in tabs) == DIAGNOSTICS_TABS:
            tabs[-1].setStyle("-fx-background-color: #9da2a8;")
            return True
    styled = False
    if isinstance(node, Parent):
        for child in node.getChildrenUnmodifiable():
            if style_tabs(child):
                styled = True
    return styled


def try_style(remaining):
    styled = False
    for window in list(Window.getWindows()):
        scene = window.getScene()
        if scene is not None and style_tabs(scene.getRoot()):
            styled = True
    if not styled and remaining > 0:
        delay = PauseTransition(Duration.millis(250))
        delay.setOnFinished(lambda event: try_style(remaining - 1))
        delay.play()
    elif not styled:
        ScriptUtil.getLogger().info("Motor Controller tab header was not available for styling")


Platform.runLater(lambda: try_style(16))
