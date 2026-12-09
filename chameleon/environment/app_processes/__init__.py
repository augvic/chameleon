import os
import re
import signal
import time
from pathlib import Path

from ...models import AppProcess
from ..command_runner import CommandRunner

# How apps are placed in systemd units (the XDG convention GNOME, KDE and Flatpak follow), with the app id in them:
# app[-<launcher>]-<app id>-<random>.scope or app[-<launcher>]-<app id>[@<random>].service, and
# dbus-:<bus>-<app id>@<n>.service for apps D-Bus started. Escaped characters (\x2d for "-") are undone first.
APP_SCOPE = re.compile(r"^app-(?P<app>.+?)(?:-\d+\.scope|@[^@]*\.service|\.service)$")
DBUS_SERVICE = re.compile(r"^dbus-:[0-9.]+-(?P<app>.+?)(?:@[^@]*)?\.service$")
ESCAPE = re.compile(r"\\x([0-9a-fA-F]{2})")
# How long ending waits for killed processes to be gone.
END_WAIT_SECONDS = 1.0
# Units of the desktop itself, never stopped even if an app process were found in one.
DESKTOP_UNITS = ("org.gnome.Shell", "gnome-session", "plasma-", "dbus", "pipewire", "wireplumber", "xdg-", "at-spi")


class AppProcesses:
    """The user's app processes, read from /proc, whether they show a window or run in the background, and a way
    to end them at once. Ending is a kill: an app asked to quit can take seconds or ask questions, while a killed
    one is gone at once and starts again cleanly."""

    def __init__(self, command_runner: CommandRunner, processes: Path = Path("/proc"), user: int | None = None) -> None:
        self.command_runner = command_runner
        self.processes = processes
        self.user = os.getuid() if user is None else user

    def running(self) -> list[AppProcess]:
        found: list[AppProcess] = []
        own = os.getpid()
        for folder in self.processes.iterdir() if self.processes.is_dir() else []:
            if not folder.name.isdigit() or int(folder.name) == own:
                continue
            try:
                if folder.stat().st_uid != self.user:
                    continue
                unit = (folder / "cgroup").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1].rsplit("/", 1)[-1]
                command = tuple(word for word in (folder / "cmdline").read_bytes().decode("utf-8", errors="replace").split("\0") if word)
            except (OSError, IndexError):
                continue
            unit = ESCAPE.sub(lambda match: chr(int(match.group(1), 16)), unit)
            dbus = DBUS_SERVICE.match(unit)
            scope = APP_SCOPE.match(unit) if dbus is None else None
            match = dbus or scope
            if match is not None and command:
                found.append(AppProcess(int(folder.name), match.group("app"), command, dbus is not None))
        return sorted(found, key=lambda process: process.pid)

    def executable(self, pid: int) -> str:
        try:
            return os.readlink(self.processes / str(pid) / "exe")
        except OSError:
            return ""

    def running_executables(self, executables: set[str]) -> list[int]:
        """The user's processes running any of these programs."""
        found: list[int] = []
        for folder in self.processes.iterdir() if executables and self.processes.is_dir() else []:
            try:
                if folder.name.isdigit() and folder.stat().st_uid == self.user and self.executable(int(folder.name)) in executables:
                    found.append(int(folder.name))
            except OSError:
                continue
        return sorted(found)

    def libraries(self, pid: int) -> str:
        try:
            return (self.processes / str(pid) / "maps").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def end(self, pids: list[int]) -> None:
        """Kills the processes and waits (a second at most) until they are gone. A process run by a systemd service
        (GNOME Software is one) has its service stopped first: systemd restarts a service whose process was killed,
        at once and in the old look, and after a few restarts refuses to start it at all for minutes. Stopping
        the service tells systemd the end is wanted; the service starts again, by D-Bus, when the app reopens."""
        services = sorted({unit for pid in pids if (unit := self.service(pid))})
        for unit in services:
            self.command_runner.run(["systemctl", "--user", "stop", "--no-block", unit], timeout=5)
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                continue
        deadline = time.monotonic() + END_WAIT_SECONDS
        while any(self.is_running(pid) for pid in pids) and time.monotonic() < deadline:
            time.sleep(0.02)
        for unit in services:
            # Restarts counted earlier would keep the service from starting again for minutes.
            self.command_runner.run(["systemctl", "--user", "reset-failed", unit], timeout=5)

    def service(self, pid: int) -> str:
        """The systemd service running the process, or "" for a scope (an app started from a menu) or none."""
        try:
            unit = (self.processes / str(pid) / "cgroup").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1].rsplit("/", 1)[-1]
        except (OSError, IndexError):
            return ""
        unescaped = ESCAPE.sub(lambda match: chr(int(match.group(1), 16)), unit)
        return unit if unit.endswith(".service") and not unescaped.startswith(DESKTOP_UNITS) else ""

    def is_running(self, pid: int) -> bool:
        """A process that ended but was never reaped (an app Chameleon itself started) counts as gone."""
        try:
            status = (self.processes / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        state = status.rsplit(")", 1)[-1].split()
        return not state or state[0] not in ("Z", "X")

    def start(self, command: tuple[str, ...]) -> None:
        self.command_runner.spawn(list(command))
