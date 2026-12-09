import json
import shlex

from ....models import AppRelaunch, OpenWindow
from ...command_runner import CommandRunner


class HyprlandWindows:
    """Hyprland through hyprctl: it lists every window with its class, workspace and geometry, closes windows by
    process, and starts a command with rules for the window it opens, so each app comes back on its workspace (and
    floating windows at their place and size)."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def is_available(self) -> bool:
        return self.command_runner.exists("hyprctl") and self.command_runner.run(["hyprctl", "version"], timeout=5).succeeded

    def windows(self) -> list[OpenWindow]:
        result = self.command_runner.run(["hyprctl", "clients", "-j"], timeout=5)
        try:
            clients = json.loads(result.stdout) if result.succeeded else []
        except json.JSONDecodeError:
            return []
        windows: list[OpenWindow] = []
        for client in clients if isinstance(clients, list) else []:
            if not isinstance(client, dict) or not client.get("class") or not client.get("mapped", True):
                continue
            at, size = client.get("at") or [0, 0], client.get("size") or [0, 0]
            workspace = client.get("workspace") or {}
            windows.append(OpenWindow(
                app=str(client["class"]), pid=int(client.get("pid") or 0), x=int(at[0]), y=int(at[1]), width=int(size[0]), height=int(size[1]),
                workspace=str(workspace.get("id", "")) if isinstance(workspace, dict) else "",
                fullscreen=bool(client.get("fullscreen")), minimized=bool(client.get("hidden")), floating=bool(client.get("floating")),
            ))
        return windows

    def close(self, apps: list[str]) -> None:
        for window in self.windows():
            if window.app in apps:
                self.command_runner.run(["hyprctl", "dispatch", "closewindow", f"pid:{window.pid}"], timeout=5)

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        for relaunch in relaunches:
            window = relaunch.windows[0]
            rules = [f"workspace {window.workspace} silent"] if window.workspace else []
            if window.floating:
                rules += ["float", f"move {window.x} {window.y}", f"size {window.width} {window.height}"]
            if window.fullscreen:
                rules.append("fullscreen")
            prefix = f"[{'; '.join(rules)}] " if rules else ""
            self.command_runner.run(["hyprctl", "dispatch", "exec", prefix + shlex.join(relaunch.command)], timeout=10)
