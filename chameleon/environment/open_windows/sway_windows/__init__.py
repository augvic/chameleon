import json
import threading
import time

from ....models import AppRelaunch, OpenWindow
from ...command_runner import CommandRunner

# How long a reopened app has to show its window before Chameleon stops waiting to move it to its workspace.
ARRIVAL_SECONDS = 15.0


class SwayWindows:
    """Sway through swaymsg: its tree lists every window with its app, workspace and geometry, and criteria close and
    move them. Sway places a new window on the focused workspace, so each reopened app is moved back to its own
    workspace (and floating windows to their place and size) once its window appears, from a background thread."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def is_available(self) -> bool:
        return self.command_runner.exists("swaymsg") and self.command_runner.run(["swaymsg", "-t", "get_version"], timeout=5).succeeded

    def windows(self) -> list[OpenWindow]:
        return [window for window, _container in self.windows_with_containers()]

    def windows_with_containers(self) -> list[tuple[OpenWindow, int]]:
        result = self.command_runner.run(["swaymsg", "-t", "get_tree", "-r"], timeout=5)
        try:
            tree = json.loads(result.stdout) if result.succeeded else {}
        except json.JSONDecodeError:
            return []
        found: list[tuple[OpenWindow, int]] = []
        self.collect(tree, "", False, found)
        return found

    def collect(self, node: object, workspace: str, floating: bool, found: list[tuple[OpenWindow, int]]) -> None:
        if not isinstance(node, dict):
            return
        if node.get("type") == "workspace":
            workspace = str(node.get("name", ""))
        app = node.get("app_id") or (node.get("window_properties") or {}).get("class")
        if app and node.get("pid"):
            rect = node.get("rect") or {}
            found.append((OpenWindow(
                app=str(app), pid=int(node["pid"]), x=int(rect.get("x", 0)), y=int(rect.get("y", 0)),
                width=int(rect.get("width", 0)), height=int(rect.get("height", 0)), workspace=workspace,
                fullscreen=bool(node.get("fullscreen_mode")), floating=floating,
            ), int(node.get("id", 0))))
        for child in node.get("nodes") or []:
            self.collect(child, workspace, floating, found)
        for child in node.get("floating_nodes") or []:
            self.collect(child, workspace, True, found)

    def close(self, apps: list[str]) -> None:
        for window in self.windows():
            if window.app in apps:
                self.command_runner.run(["swaymsg", f"[pid={window.pid}]", "kill"], timeout=5)

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        known = {container for _window, container in self.windows_with_containers()}
        for relaunch in relaunches:
            self.command_runner.run(["swaymsg", "exec", "--", *relaunch.command], timeout=10)
        threading.Thread(target=self.place_when_shown, args=(relaunches, known), daemon=True).start()

    def place_when_shown(self, relaunches: list[AppRelaunch], known: set[int]) -> None:
        waiting = {relaunch.app: relaunch.windows[0] for relaunch in relaunches}
        deadline = time.monotonic() + ARRIVAL_SECONDS
        while waiting and time.monotonic() < deadline:
            for window, container in self.windows_with_containers():
                target = waiting.get(window.app)
                if target is None or container in known:
                    continue
                known.add(container)
                del waiting[window.app]
                commands = [f"move to workspace {target.workspace}"] if target.workspace else []
                if target.floating:
                    commands += ["floating enable", f"move position {target.x} {target.y}", f"resize set {target.width} {target.height}"]
                if commands:
                    self.command_runner.run(["swaymsg", f"[con_id={container}]", ", ".join(commands)], timeout=5)
            time.sleep(0.25)
