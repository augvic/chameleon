import os
import subprocess
import time
from pathlib import Path

from chameleon.backends.gtk4.background_apps import QUIT_WHEN_CLOSED_SCRIPT, BackgroundApps
from chameleon.models import CommandResult


class SessionBus:
    """GTK applications on a session bus: (pid, libadwaita, windows, has quit) per bus name."""

    def __init__(self, processes: Path, apps: dict[str, tuple[int, bool, int, bool]]) -> None:
        self.apps = apps
        self.calls: list[list[str]] = []
        self.spawned: list[list[str]] = []
        for pid, libadwaita, _windows, _quit in apps.values():
            folder = processes / str(pid)
            folder.mkdir(parents=True)
            (folder / "maps").write_text("/usr/lib/libadwaita-1.so.0\n" if libadwaita else "/usr/lib/libgtk-4.so.1\n")

    def exists(self, program: str) -> bool:
        return True

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        self.calls.append(arguments)
        if "org.freedesktop.DBus.ListNames" in arguments:
            return CommandResult(0, "(['org.freedesktop.DBus', ':1.42', 'org.gnome.Shell', 'org.kde.dolphin-1', " + ", ".join(f"'{name}'" for name in self.apps) + "],)", "")
        if "org.freedesktop.DBus.GetConnectionUnixProcessID" in arguments:
            return CommandResult(0, f"(uint32 {self.apps[arguments[-1]][0]},)", "")
        service = arguments[arguments.index("--dest") + 1]
        if service not in self.apps:
            return CommandResult(1, "", "no such name")
        _pid, _libadwaita, windows, can_quit = self.apps[service]
        path = arguments[arguments.index("--object-path") + 1]
        if arguments[1] == "introspect":
            if path.endswith("/window"):
                return CommandResult(0, "node /x/window {\n" + "".join(f"  node {index} {{}};\n" for index in range(1, windows + 1)) + "};", "")
            return CommandResult(0, "interface org.gtk.Application {", "")
        if "org.gtk.Actions.List" in arguments:
            return CommandResult(0, "(['about', 'quit'],)" if can_quit else "(['about'],)", "")
        return CommandResult(0, "()", "")

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        self.spawned.append(arguments)


def test_each_libadwaita_app_that_can_quit_gets_a_waiter(tmp_path: Path) -> None:
    bus = SessionBus(tmp_path / "proc", {
        "org.gnome.Nautilus": (10, True, 0, True),
        "org.gnome.Software": (11, True, 1, True),
        "org.gnome.Calculator": (12, True, 0, False),
        "org.example.PlainGtk": (13, False, 0, True),
    })
    touched = BackgroundApps(bus, tmp_path / "proc").restart_when_closed()  # type: ignore[arg-type]
    assert touched == ["org.gnome.Nautilus", "org.gnome.Software"]
    # Nothing is quit from here: the waiter checks which windows are really shown, at once and then every 2 s.
    assert not any("org.gtk.Actions.Activate" in call for call in bus.calls)
    assert bus.spawned == [
        ["sh", "-c", QUIT_WHEN_CLOSED_SCRIPT, "chameleon-quit-when-closed", "org.gnome.Nautilus", "/org/gnome/Nautilus", "10"],
        ["sh", "-c", QUIT_WHEN_CLOSED_SCRIPT, "chameleon-quit-when-closed", "org.gnome.Software", "/org/gnome/Software", "11"],
    ]


def test_app_ids_with_dashes_use_gtk_object_paths(tmp_path: Path) -> None:
    bus = SessionBus(tmp_path / "proc", {"io.github.some-app": (20, True, 0, True)})
    BackgroundApps(bus, tmp_path / "proc").restart_when_closed()  # type: ignore[arg-type]
    assert bus.spawned[0][5] == "/io/github/some_app"


def test_desktop_services_are_never_touched(tmp_path: Path) -> None:
    bus = SessionBus(tmp_path / "proc", {"org.gnome.Shell.Extensions": (30, True, 0, True), "org.gnome.SettingsDaemon.Color": (31, True, 0, True)})
    assert BackgroundApps(bus, tmp_path / "proc").restart_when_closed() == []  # type: ignore[arg-type]


FAKE_GDBUS = """#!/bin/sh
# Answers like a session with one app on the accessibility bus; its windows are in $WINDOWS (shown) and
# $EXPORTED (on D-Bus); $LISTED=no takes it off the accessibility bus.
case "$*" in
    *org.a11y.Bus.GetAddress*) echo "('unix:path=/fake/a11y',)" ;;
    *atspi.Registry*GetChildren*) [ "$LISTED" = no ] && echo "(@a(so) [],)" || echo "([(':1.9', objectpath '/org/a11y/atspi/accessible/root')],)" ;;
    *GetConnectionUnixProcessID*) echo "(uint32 $APP_PID,)" ;;
    *":1.9"*GetChildren*) printf '(['; i=0; while [ "$i" -lt "$WINDOWS" ]; do printf "(':1.9', objectpath '/w/%s'), " "$i"; i=$((i + 1)); done; echo '],)' ;;
    *introspect*/window*) i=0; while [ "$i" -lt "$EXPORTED" ]; do echo "  node $i {"; i=$((i + 1)); done ;;
    *introspect*) echo "interface org.gtk.Application {" ;;
    *Activate*quit*) echo quit >> "$LOG" ;;
esac
"""


def run_waiter(tmp_path: Path, windows: int, exported: int, listed: bool = True, seconds: float = 4) -> tuple[subprocess.Popen[bytes], str]:
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir(exist_ok=True)
    (bin_folder / "gdbus").write_text(FAKE_GDBUS)
    (bin_folder / "gdbus").chmod(0o755)
    app = subprocess.Popen(["sleep", "60"])
    log = tmp_path / "log"
    environment = {
        "PATH": f"{bin_folder}:{os.environ['PATH']}", "APP_PID": str(app.pid), "WINDOWS": str(windows), "EXPORTED": str(exported),
        "LISTED": "yes" if listed else "no", "LOG": str(log),
    }
    waiter = subprocess.Popen(["sh", "-c", QUIT_WHEN_CLOSED_SCRIPT, "waiter", "org.example.App", "/org/example/App", str(app.pid), "1"], env=environment)
    try:
        waiter.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        waiter.kill()
    time.sleep(0.2)
    return app, log.read_text() if log.exists() else ""


def test_an_app_showing_nothing_that_ignores_quit_is_asked_to_end(tmp_path: Path) -> None:
    # A hidden window is still exported on D-Bus, as Software does; the accessibility bus shows none.
    app, log = run_waiter(tmp_path, windows=0, exported=1)
    assert log == "quit\n" and app.poll() is not None


def test_an_app_with_a_window_shown_is_left_alone(tmp_path: Path) -> None:
    app, log = run_waiter(tmp_path, windows=1, exported=1, seconds=2)
    assert log == "" and app.poll() is None
    app.kill()


def test_an_app_missing_from_accessibility_is_judged_by_its_exported_windows(tmp_path: Path) -> None:
    app, log = run_waiter(tmp_path, windows=0, exported=1, listed=False, seconds=2)
    assert log == "" and app.poll() is None
    app.kill()
