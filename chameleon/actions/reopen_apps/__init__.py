import re
import threading
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from ...catalog import DesktopEntries
from ...configuration import Configuration
from ...environment import AppProcesses, OpenWindows
from ...models import AppProcess, AppRelaunch, DesktopEntry, OpenWindow

Result = TypeVar("Result")
# Apps that only show a new look when they start again: libadwaita and GTK 4 apps read the scheme once, and Qt apps
# keep parts of the old palette and icons. GTK 3 apps restyle live through the generated theme, and Electron apps
# draw their own colors, so they are left open.
RESTART_LIBRARIES = ("libadwaita-1", "libgtk-4.so", "libQt6Widgets", "libQt5Widgets")
SKIPPED_CATEGORIES = frozenset({"TerminalEmulator"})
# Words in a command line that start an app with no window, to wait in the background (GNOME Software, EasyEffects).
BACKGROUND_OPTIONS = frozenset({"--gapplication-service", "--service-mode", "--hide-window", "--background", "--hidden", "--minimized", "--tray", "--daemon"})
# Programs that run other programs: a process of one says nothing of which app it is.
INTERPRETER = re.compile(r"^(python[0-9.]*|perl[0-9.]*|ruby[0-9.]*|node|nodejs|java|gjs(-console)?|sh|bash|dash|zsh|env|bwrap|flatpak.*|electron[0-9]*|qemu.*|wine.*|mono)$")
# Apps whose process is not gone even after a kill (one stuck in the kernel) are reopened once they are, for this long.
LATE_EXIT_SECONDS = 60.0
# Reopening waits for the apps' windows to be back before the change counts as done, so the screen is shown again
# only once they are: for this long at most, so an app that never opens a window cannot hold the dark screen.
WINDOWS_WAIT_SECONDS = 8.0
# Once every app shows a window, apps that had several get this much longer to bring the others back: some restore
# all their windows (Dolphin), others open just one.
EXTRA_WINDOWS_SECONDS = 1.0
WINDOWS_POLL_SECONDS = 0.1


class ReopenApps:
    """Ends the apps that only show a new color scheme or icon theme once they start again, and starts them again:
    apps with windows open where their windows were, and apps running in the background (GNOME Software, Files,
    apps in the tray) the way they were started, so none keeps the old look until the next login.

    Apps are killed rather than asked to close: asking takes seconds for some apps (saving a session, ending helpers)
    and brings them back after the screen is shown again, so the user is told up front that unsaved work is lost.
    Terminals are never ended, as that would end what runs in them."""

    def __init__(
        self, configuration: Configuration, open_windows: OpenWindows, desktop_entries: DesktopEntries, app_processes: AppProcesses,
        autostart: list[Path] | None = None,
    ) -> None:
        self.application_id = configuration.application_id
        self.open_windows = open_windows
        self.desktop_entries = desktop_entries
        self.app_processes = app_processes
        self.autostart = autostart if autostart is not None else [configuration.config_home / "autostart", Path("/etc/xdg/autostart")]

    def candidates(self) -> list[AppRelaunch]:
        """Apps with windows first, then apps running in the background."""
        manager = self.open_windows.available()
        windows = manager.windows() if manager is not None else []
        grouped: dict[str, list[OpenWindow]] = {}
        for window in windows:
            grouped.setdefault(window.app, []).append(window)
        relaunches: list[AppRelaunch] = []
        shown: set[str] = set()
        for app, app_windows in grouped.items():
            entry = self.desktop_entries.find(app)
            if entry is not None:
                shown.add(entry.identifier)
            if entry is None or not self.can_restart(entry) or not any(self.needs_restart(window.pid) for window in app_windows):
                continue
            pids = tuple(sorted({window.pid for window in app_windows if window.pid > 0}))
            relaunches.append(AppRelaunch(app, entry.name, entry.path, entry.command, tuple(app_windows), pids))
        return relaunches + self.background(shown, {window.pid for window in windows})

    def background(self, shown: set[str], window_pids: set[int]) -> list[AppRelaunch]:
        """Apps whose processes show no window. Only an app that was started in the background (at login, or as a
        service) is started that way again; others are opened anew the next time the user opens them."""
        grouped: dict[str, list[AppProcess]] = {}
        for process in self.app_processes.running():
            grouped.setdefault(process.app, []).append(process)
        relaunches: list[AppRelaunch] = []
        for app, processes in grouped.items():
            if any(process.pid in window_pids for process in processes):
                continue
            restarting = [process for process in processes if self.needs_restart(process.pid)]
            if not restarting:
                continue
            entry = self.background_entry(app)
            if entry is None or entry.identifier in shown or not self.can_restart(entry):
                continue
            main = restarting[0]
            command = main.command if not main.dbus_activated and self.started_in_background(entry, main) else ()
            relaunches.append(AppRelaunch(app, entry.name, entry.path, command, (), tuple(process.pid for process in restarting), background=True))
        return relaunches

    def background_entry(self, app: str) -> DesktopEntry | None:
        """A unit names the app after the launcher that started it, when there is one (app-gnome-org.gnome.Software,
        app-flatpak-org.keepassxc.KeePassXC): a first word with no dot is tried as a launcher first."""
        launcher, _, rest = app.partition("-")
        names = [rest, app] if rest and "." not in launcher else [app]
        return next((entry for entry in map(self.desktop_entries.find, names) if entry is not None), None)

    def can_restart(self, entry: DesktopEntry) -> bool:
        return not entry.terminal and not SKIPPED_CATEGORIES & set(entry.categories) and self.application_id not in entry.identifier

    def started_in_background(self, entry: DesktopEntry, process: AppProcess) -> bool:
        return bool(BACKGROUND_OPTIONS & set(process.command)) or any((folder / entry.identifier).is_file() for folder in self.autostart)

    def around(self, relaunches: list[AppRelaunch], operation: Callable[[], Result]) -> Result:
        """Runs the operation with those apps ended, and starts them again after it."""
        if not relaunches:
            return operation()
        ended = {pid for relaunch in relaunches for pid in relaunch.pids}
        executables = {executable for pid in ended if (executable := self.app_processes.executable(pid)) and not self.is_interpreter(executable)}
        self.close(relaunches)
        try:
            return operation()
        finally:
            # Something may have started one of these apps again meanwhile (GNOME Shell's search asks Software and
            # Files over D-Bus): it holds the old look, and opening the app would only show its window.
            restarted = [pid for pid in self.app_processes.running_executables(executables) if pid not in ended]
            if restarted:
                self.app_processes.end(restarted)
            self.reopen(relaunches)

    def close(self, relaunches: list[AppRelaunch]) -> None:
        unknown = [relaunch.app for relaunch in relaunches if not relaunch.pids and relaunch.windows]
        manager = self.open_windows.available()
        if unknown and manager is not None:
            # A window whose process the desktop does not know can only be closed, as its close button would.
            manager.close(unknown)
        self.app_processes.end([pid for relaunch in relaunches for pid in relaunch.pids])

    def is_interpreter(self, executable: str) -> bool:
        """Programs that run many unrelated things (scripts, sandboxes): a new process of one is not the same app."""
        return INTERPRETER.match(Path(executable).name) is not None

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        ended = [relaunch for relaunch in relaunches if not self.is_running(relaunch)]
        self.start(ended)
        late = [relaunch for relaunch in relaunches if relaunch not in ended]
        if late:
            threading.Thread(target=self.reopen_when_ended, args=(late,), daemon=True).start()
        self.wait_for_windows(ended)

    def wait_for_windows(self, relaunches: list[AppRelaunch]) -> None:
        """Returns once the reopened apps show their windows again (see WINDOWS_WAIT_SECONDS)."""
        expected = Counter({relaunch.app: len(relaunch.windows) for relaunch in relaunches if relaunch.windows and not relaunch.background})
        if not expected:
            return
        deadline = time.monotonic() + WINDOWS_WAIT_SECONDS
        all_shown_at = 0.0
        while time.monotonic() < deadline:
            manager = self.open_windows.available()
            if manager is None:
                return
            shown = Counter(window.app for window in manager.windows())
            if all(shown[app] >= count for app, count in expected.items()):
                return
            if all(shown[app] > 0 for app in expected):
                all_shown_at = all_shown_at or time.monotonic()
                if time.monotonic() - all_shown_at >= EXTRA_WINDOWS_SECONDS:
                    return
            time.sleep(WINDOWS_POLL_SECONDS)

    def start(self, relaunches: list[AppRelaunch]) -> None:
        shown = [relaunch for relaunch in relaunches if not relaunch.background]
        manager = self.open_windows.available()
        if shown and manager is not None:
            manager.reopen(shown)
        for relaunch in relaunches:
            if relaunch.background and relaunch.command:
                self.app_processes.start(relaunch.command)

    def reopen_when_ended(self, relaunches: list[AppRelaunch]) -> None:
        deadline = time.monotonic() + LATE_EXIT_SECONDS
        waiting = list(relaunches)
        while waiting and time.monotonic() < deadline:
            ended = [relaunch for relaunch in waiting if not self.is_running(relaunch)]
            if ended:
                self.start(ended)
            waiting = [relaunch for relaunch in waiting if relaunch not in ended]
            time.sleep(0.2)

    def is_running(self, relaunch: AppRelaunch) -> bool:
        return any(self.app_processes.is_running(pid) for pid in relaunch.pids)

    def needs_restart(self, pid: int) -> bool:
        maps = self.app_processes.libraries(pid) if pid > 0 else ""
        return any(library in maps for library in RESTART_LIBRARIES)
