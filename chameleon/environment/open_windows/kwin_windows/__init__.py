import json
import re
from pathlib import Path

from ....models import AppRelaunch, OpenWindow
from ...command_runner import CommandRunner

KWIN = ["--session", "--dest", "org.kde.KWin"]
WINDOW_ID = re.compile(r"\{[0-9a-fA-F-]{36}\}")
PROPERTY = re.compile(r"'(\w+)': <([^>]*)>")
CLOSE_SCRIPT = "chameleon-close"
PLACE_SCRIPT = "chameleon-place"
# Closes the windows of the apps listed, as their close buttons would.
CLOSE_TEMPLATE = """const apps = @APPS@;
for (const window of workspace.windowList()) {
    if (window.normalWindow && apps.includes(window.desktopFileName))
        window.closeWindow();
}
"""
# Puts each reopened window where its app's window was, once, as windows of those apps appear.
PLACE_TEMPLATE = """const plan = @PLAN@;
function place(window) {
    const index = plan.findIndex(entry => entry.app === window.desktopFileName);
    if (index < 0 || !window.normalWindow)
        return;
    const entry = plan.splice(index, 1)[0];
    const desktop = workspace.desktops.find(candidate => candidate.id === entry.workspace);
    if (desktop)
        window.desktops = [desktop];
    window.frameGeometry = {x: entry.x, y: entry.y, width: entry.width, height: entry.height};
    if (entry.maximized)
        window.setMaximize(true, true);
    if (entry.fullscreen)
        window.fullScreen = true;
    if (entry.minimized)
        window.minimized = true;
}
workspace.windowAdded.connect(place);
"""


class KwinWindows:
    """KDE Plasma (and KWin anywhere) through KWin's own D-Bus interfaces: its window search lists every window,
    getWindowInfo tells where each one is, and small KWin scripts close and place them."""

    def __init__(self, command_runner: CommandRunner, scripts: Path) -> None:
        self.command_runner = command_runner
        self.scripts = scripts

    def is_available(self) -> bool:
        result = self.command_runner.run(["gdbus", "introspect", *KWIN, "--object-path", "/WindowsRunner"], timeout=5)
        return result.succeeded and "org.kde.krunner1" in result.stdout

    def windows(self) -> list[OpenWindow]:
        matches = self.command_runner.run(["gdbus", "call", *KWIN, "--object-path", "/WindowsRunner", "--method", "org.kde.krunner1.Match", ""], timeout=5)
        windows: list[OpenWindow] = []
        for window_id in dict.fromkeys(WINDOW_ID.findall(matches.stdout)):
            info = self.command_runner.run(["gdbus", "call", *KWIN, "--object-path", "/KWin", "--method", "org.kde.KWin.getWindowInfo", window_id], timeout=5)
            window = self.window(dict(PROPERTY.findall(info.stdout))) if info.succeeded else None
            if window is not None:
                windows.append(window)
        return windows

    def window(self, properties: dict[str, str]) -> OpenWindow | None:
        app = properties.get("desktopFile", "").strip("'")
        if not app or properties.get("type", "0") != "0":
            return None

        def number(key: str) -> int:
            try:
                return round(float(properties.get(key, "0")))
            except ValueError:
                return 0

        desktops = re.findall(r"'([^']+)'", properties.get("desktops", ""))
        return OpenWindow(
            app=app, pid=number("pid"), x=number("x"), y=number("y"), width=number("width"), height=number("height"),
            workspace=desktops[0] if len(desktops) == 1 else "",
            maximized=all(properties.get(key, "0") not in ("0", "false") for key in ("maximizeHorizontal", "maximizeVertical")),
            fullscreen=properties.get("fullscreen") == "true", minimized=properties.get("minimized") == "true",
        )

    def close(self, apps: list[str]) -> None:
        self.run_script(CLOSE_SCRIPT, CLOSE_TEMPLATE.replace("@APPS@", json.dumps(apps)))

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        plan = [
            {"app": window.app, "x": window.x, "y": window.y, "width": window.width, "height": window.height, "workspace": window.workspace,
             "maximized": window.maximized, "fullscreen": window.fullscreen, "minimized": window.minimized}
            for relaunch in relaunches for window in relaunch.windows
        ]
        self.run_script(PLACE_SCRIPT, PLACE_TEMPLATE.replace("@PLAN@", json.dumps(plan)))
        for relaunch in relaunches:
            # The entry's own command, as a menu runs it with no file; gio launch only for entries without one.
            self.command_runner.spawn(list(relaunch.command) if relaunch.command else ["gio", "launch", str(relaunch.desktop_file)])

    def run_script(self, name: str, text: str) -> None:
        """A script of the same name loaded earlier is unloaded first: KWin keeps scripts until told otherwise."""
        self.scripts.mkdir(parents=True, exist_ok=True)
        path = self.scripts / f"{name}.js"
        path.write_text(text, encoding="utf-8")
        scripting = ["gdbus", "call", *KWIN, "--object-path", "/Scripting", "--method"]
        self.command_runner.run([*scripting, "org.kde.kwin.Scripting.unloadScript", name], timeout=5)
        self.command_runner.run([*scripting, "org.kde.kwin.Scripting.loadScript", str(path), name], timeout=5)
        self.command_runner.run([*scripting, "org.kde.kwin.Scripting.start"], timeout=5)
