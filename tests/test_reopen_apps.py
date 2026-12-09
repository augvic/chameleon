import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from chameleon.actions.reopen_apps import ReopenApps
from chameleon.catalog import DesktopEntries
from chameleon.configuration import Configuration
from chameleon.environment import AppProcesses, GSettings
from chameleon.environment.open_windows import GnomeWindows, HyprlandWindows, KwinWindows, SwayWindows
from chameleon.models import AppRelaunch, CommandResult, OpenWindow

from .conftest import FakeCommandRunner


def write_entry(configuration: Configuration, name: str, text: str) -> Path:
    folder = configuration.data_home / "applications"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("[Desktop Entry]\nType=Application\n" + text)
    return path


def test_desktop_entries_are_found_by_id_name_or_window_class(configuration: Configuration) -> None:
    write_entry(configuration, "org.gnome.Calculator.desktop", "Name=Calculator\nExec=gnome-calculator %U\nCategories=GNOME;Utility;\n")
    write_entry(configuration, "firefox.desktop", "Name=Firefox\nExec=firefox %u\nStartupWMClass=Navigator\n")
    write_entry(configuration, "org.gnome.Console.desktop", "Name=Console\nExec=kgx\nCategories=System;TerminalEmulator;\n")
    entries = DesktopEntries(configuration)
    calculator = entries.find("org.gnome.Calculator.desktop")
    assert calculator is not None and calculator.name == "Calculator" and calculator.command == ("gnome-calculator",)
    assert entries.find("org.gnome.Calculator") == calculator
    found = entries.find("Navigator")
    assert found is not None and found.name == "Firefox"
    console = entries.find("org.gnome.Console")
    assert console is not None and "TerminalEmulator" in console.categories
    assert entries.find("no.such.App") is None


class FakeManager:
    def __init__(self, windows: list[OpenWindow]) -> None:
        self.listed = windows
        self.closed: list[list[str]] = []
        self.reopened: list[list[str]] = []

    def is_available(self) -> bool:
        return True

    def windows(self) -> list[OpenWindow]:
        return self.listed

    def close(self, apps: list[str]) -> None:
        self.closed.append(apps)

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        self.reopened.append([relaunch.app for relaunch in relaunches])
        self.listed = self.listed + [window for relaunch in relaunches for window in relaunch.windows]


class SlowManager(FakeManager):
    """Reopened windows show up only after some lists: each (app, lists before it shows) in order of appearance."""

    def __init__(self, arrivals: list[tuple[str, int]]) -> None:
        super().__init__([])
        self.arrivals = arrivals
        self.lists = 0

    def windows(self) -> list[OpenWindow]:
        self.lists += 1
        return [window(app, 100 + index) for index, (app, after) in enumerate(self.arrivals) if self.lists > after]

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        self.reopened.append([relaunch.app for relaunch in relaunches])


class FakeOpenWindows:
    def __init__(self, manager: FakeManager) -> None:
        self.manager = manager

    def available(self) -> FakeManager:
        return self.manager


class FakeProcesses(AppProcesses):
    """/proc in a folder; ending a process removes it, unless it is listed as stuck."""

    def __init__(self, processes: Path, stuck: set[int] | None = None) -> None:
        super().__init__(FakeCommandRunner(), processes, os.getuid())
        self.stuck = stuck or set()
        self.ended: list[int] = []
        self.started: list[tuple[str, ...]] = []

    def end(self, pids: list[int]) -> None:
        self.ended.extend(pids)
        for pid in pids:
            if pid not in self.stuck:
                shutil.rmtree(self.processes / str(pid), ignore_errors=True)

    def start(self, command: tuple[str, ...]) -> None:
        self.started.append(command)


def process(processes: Path, pid: int, libraries: str, unit: str = "", command: str = "app") -> None:
    folder = processes / str(pid)
    folder.mkdir(parents=True)
    (folder / "maps").write_text(libraries)
    (folder / "stat").write_text(f"{pid} (app) S 1 2 3")
    (folder / "cgroup").write_text(f"0::/user.slice/user-1000.slice/user@1000.service/app.slice/{unit or 'session.scope'}\n")
    (folder / "cmdline").write_bytes(command.replace(" ", "\0").encode() + b"\0")


def window(app: str, pid: int) -> OpenWindow:
    return OpenWindow(app=app, pid=pid, x=10, y=20, width=300, height=200, workspace="0")


def test_only_apps_that_need_a_restart_and_can_come_back_are_offered(configuration: Configuration, tmp_path: Path) -> None:
    processes = tmp_path / "proc"
    write_entry(configuration, "org.gnome.Nautilus.desktop", "Name=Files\nExec=nautilus --new-window\n")
    write_entry(configuration, "org.kde.dolphin.desktop", "Name=Dolphin\nExec=dolphin %u\n")
    write_entry(configuration, "org.gnome.Console.desktop", "Name=Console\nExec=kgx\nCategories=TerminalEmulator;\n")
    write_entry(configuration, "bitwarden.desktop", "Name=Bitwarden\nExec=bitwarden\n")
    write_entry(configuration, "io.github.chameleon.desktop", "Name=Chameleon\nExec=chameleon\n")
    process(processes, 1, "/usr/lib/libadwaita-1.so.0\n")
    process(processes, 2, "/usr/lib/libQt6Widgets.so.6\n")
    process(processes, 3, "/usr/lib/libadwaita-1.so.0\n")
    process(processes, 4, "/usr/lib/libgtk-3.so.0\n")
    process(processes, 5, "/usr/lib/libQt6Widgets.so.6\n")
    process(processes, 6, "/usr/lib/libadwaita-1.so.0\n")
    windows = [window("org.gnome.Nautilus.desktop", 1), window("org.kde.dolphin", 2), window("org.gnome.Console.desktop", 3),
               window("bitwarden.desktop", 4), window("io.github.chameleon.desktop", 5), window("unknown.App", 6)]
    reopen = ReopenApps(configuration, FakeOpenWindows(FakeManager(windows)), DesktopEntries(configuration), FakeProcesses(processes), [])  # type: ignore[arg-type]
    assert [(relaunch.app, relaunch.name, relaunch.pids) for relaunch in reopen.candidates()] == [("org.gnome.Nautilus.desktop", "Files", (1,)), ("org.kde.dolphin", "Dolphin", (2,))]


def test_apps_running_in_the_background_are_found_through_their_systemd_unit(configuration: Configuration, tmp_path: Path) -> None:
    processes = tmp_path / "proc"
    autostart = tmp_path / "autostart"
    autostart.mkdir()
    for name, text in (("org.gnome.Software.desktop", "Name=Software\nExec=gnome-software %U\n"), ("org.gnome.Nautilus.desktop", "Name=Files\nExec=nautilus\n"),
                       ("org.keepassxc.KeePassXC.desktop", "Name=KeePassXC\nExec=keepassxc\n"), ("org.gnome.Calculator.desktop", "Name=Calculator\nExec=gnome-calculator\n"),
                       ("org.gnome.Ptyxis.desktop", "Name=Ptyxis\nExec=ptyxis\nCategories=TerminalEmulator;\n"), ("org.kde.dolphin.desktop", "Name=Dolphin\nExec=dolphin\n")):
        write_entry(configuration, name, text)
    (autostart / "org.keepassxc.KeePassXC.desktop").write_text("[Desktop Entry]\nExec=keepassxc\n")
    process(processes, 10, "libadwaita-1", "app-gnome-org.gnome.Software-10.scope", "gnome-software --gapplication-service")
    process(processes, 11, "libadwaita-1", "dbus-:1.2-org.gnome.Nautilus@0.service", "nautilus --gapplication-service")
    process(processes, 12, "libQt6Widgets", "app-flatpak-org.keepassxc.KeePassXC-12.scope", "keepassxc")
    process(processes, 13, "libadwaita-1", "app-gnome-org.gnome.Calculator-13.scope", "gnome-calculator")
    process(processes, 14, "libadwaita-1", "app-org.gnome.Ptyxis-14.scope", "ptyxis --gapplication-service")
    process(processes, 15, "libgtk-3.so.0", "app-gnome-org.gnome.Evolution\\x2dalarm\\x2dnotify-15.scope", "evolution-alarm-notify")
    process(processes, 16, "libadwaita-1", "xdg-desktop-portal-gnome.service", "xdg-desktop-portal-gnome")
    process(processes, 17, "libQt6Widgets", "app-org.kde.dolphin@autostart.service", "dolphin --daemon")
    process(processes, 18, "libadwaita-1", "app-gnome-org.gnome.Software-10.scope", "gnome-software-helper")
    manager = FakeManager([window("org.gnome.Calculator.desktop", 13)])
    reopen = ReopenApps(configuration, FakeOpenWindows(manager), DesktopEntries(configuration), FakeProcesses(processes), [autostart])  # type: ignore[arg-type]
    background = [(relaunch.name, relaunch.pids, relaunch.command) for relaunch in reopen.candidates() if relaunch.background]
    # Software and Dolphin come back in the background as they ran; KeePassXC as it starts at login; Files when D-Bus
    # next needs it. The calculator has a window; terminals, GTK 3 apps and desktop services are left alone.
    assert background == [
        ("Software", (10, 18), ("gnome-software", "--gapplication-service")),
        ("Files", (11,), ()),
        ("KeePassXC", (12,), ("keepassxc",)),
        ("Dolphin", (17,), ("dolphin", "--daemon")),
    ]


def test_apps_are_ended_around_the_change_and_started_again(configuration: Configuration, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    processes = tmp_path / "proc"
    process(processes, 1, "libadwaita-1")
    process(processes, 2, "libQt6Widgets")
    process(processes, 3, "libadwaita-1")
    process(processes, 4, "libadwaita-1")
    manager = FakeManager([])
    app_processes = FakeProcesses(processes, stuck={2})
    reopen = ReopenApps(configuration, FakeOpenWindows(manager), DesktopEntries(configuration), app_processes, [])  # type: ignore[arg-type]
    relaunches = [AppRelaunch(app, app, Path("/x.desktop"), ("x",), (window(app, pid),), (pid,)) for app, pid in (("quick", 1), ("stuck", 2))]
    relaunches += [AppRelaunch("software", "Software", Path("/s.desktop"), ("gnome-software", "--gapplication-service"), (), (3,), background=True),
                   AppRelaunch("files", "Files", Path("/f.desktop"), (), (), (4,), background=True),
                   AppRelaunch("no-pid", "No pid", Path("/n.desktop"), ("n",), (window("no-pid", 0),))]
    steps: list[str] = []
    result = reopen.around(relaunches, lambda: steps.append("applied") or "report")
    assert result == "report" and steps == ["applied"]
    assert app_processes.ended == [1, 2, 3, 4] and manager.closed == [["no-pid"]]
    assert manager.reopened == [["quick", "no-pid"]] and app_processes.started == [("gnome-software", "--gapplication-service")]
    # A process still there after the kill is started again once it is gone.
    shutil.rmtree(processes / "2")
    time.sleep(0.6)
    assert manager.reopened == [["quick", "no-pid"], ["stuck"]]


def test_reopening_waits_until_the_apps_show_their_windows_again(configuration: Configuration, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("chameleon.actions.reopen_apps.WINDOWS_POLL_SECONDS", 0.01)
    relaunches = [AppRelaunch("files", "Files", Path("/f.desktop"), ("f",), (window("files", 1),), (1,)),
                  AppRelaunch("dolphin", "Dolphin", Path("/d.desktop"), ("d",), (window("dolphin", 2), window("dolphin", 2)), (2,)),
                  AppRelaunch("software", "Software", Path("/s.desktop"), ("s",), (), (3,), background=True)]
    # Every window comes back: done as soon as the last one shows.
    manager = SlowManager([("files", 5), ("dolphin", 10), ("dolphin", 20)])
    reopen = ReopenApps(configuration, FakeOpenWindows(manager), DesktopEntries(configuration), FakeProcesses(tmp_path / "proc"), [])  # type: ignore[arg-type]
    reopen.reopen(relaunches)
    assert manager.lists == 21
    # An app that brings back one window of two is given a moment more, then no longer waited for.
    monkeypatch.setattr("chameleon.actions.reopen_apps.EXTRA_WINDOWS_SECONDS", 0.1)
    manager = SlowManager([("files", 2), ("dolphin", 3)])
    reopen = ReopenApps(configuration, FakeOpenWindows(manager), DesktopEntries(configuration), FakeProcesses(tmp_path / "proc"), [])  # type: ignore[arg-type]
    started = time.monotonic()
    reopen.reopen(relaunches)
    assert 0.1 <= time.monotonic() - started < 1.0
    # An app that never opens a window cannot hold the dark screen for longer than the wait.
    monkeypatch.setattr("chameleon.actions.reopen_apps.WINDOWS_WAIT_SECONDS", 0.2)
    manager = SlowManager([("files", 2)])
    reopen = ReopenApps(configuration, FakeOpenWindows(manager), DesktopEntries(configuration), FakeProcesses(tmp_path / "proc"), [])  # type: ignore[arg-type]
    started = time.monotonic()
    reopen.reopen(relaunches)
    assert 0.2 <= time.monotonic() - started < 1.0


def test_ending_kills_at_once_and_unreaped_processes_count_as_gone(tmp_path: Path) -> None:
    child = subprocess.Popen(["sleep", "30"])
    app_processes = AppProcesses(FakeCommandRunner())
    started = time.monotonic()
    app_processes.end([child.pid])
    # Never reaped, the child stays a zombie: it is gone all the same, and ending did not wait for it.
    assert not app_processes.is_running(child.pid) and time.monotonic() - started < 0.5
    child.wait()


class Replies(FakeCommandRunner):
    def __init__(self, replies: dict[str, str]) -> None:
        super().__init__({"gsettings", "hyprctl", "swaymsg", "gnome-shell"})
        self.replies = replies

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        for key, reply in self.replies.items():
            if key in arguments:
                self.calls.append(arguments)
                return CommandResult(0, reply, "")
        return super().run(arguments, extra_environment, timeout, input_text)


def test_gnome_windows_come_from_the_extension_and_reopen_with_a_plan(tmp_path: Path) -> None:
    listing = [{"app": "org.gnome.Calculator.desktop", "pid": 7, "x": 333, "y": 222, "width": 360, "height": 616, "workspace": 1, "maximized": False, "fullscreen": False, "minimized": False}]
    runner = Replies({"io.github.chameleon.Windows.List": f"('{json.dumps(listing)}',)\n"})
    gnome = GnomeWindows(runner, GSettings(runner), tmp_path)
    windows = gnome.windows()
    assert windows == [OpenWindow("org.gnome.Calculator.desktop", 7, 333, 222, 360, 616, "1")]
    gnome.reopen([AppRelaunch("org.gnome.Calculator.desktop", "Calculator", Path("/a/org.gnome.Calculator.desktop"), ("gnome-calculator",), tuple(windows))])
    place = next(call for call in runner.calls if "io.github.chameleon.Windows.Place" in call)
    assert json.loads(place[-1])[0] | {} == {"app": "org.gnome.Calculator.desktop", "x": 333, "y": 222, "width": 360, "height": 616, "workspace": 1, "maximized": False, "fullscreen": False, "minimized": False}
    assert runner.calls[-1] == ["gnome-calculator"]


def test_gnome_extension_is_installed_for_the_running_shell_and_enabled(tmp_path: Path) -> None:
    runner = Replies({"--version": "GNOME Shell 51.2\n"})
    runner.gsettings_values["org.gnome.shell/enabled-extensions"] = "['user-theme@gnome-shell-extensions.gcampax.github.com']"
    runner.gsettings_values["org.gnome.shell/disabled-extensions"] = "@as []"
    original = runner.run

    def run(arguments: list[str], *rest, **named) -> CommandResult:  # type: ignore[no-untyped-def]
        if arguments[:2] == ["gsettings", "list-keys"]:
            return CommandResult(0, "enabled-extensions disabled-extensions", "")
        return original(arguments, *rest, **named)

    runner.run = run  # type: ignore[method-assign]
    gnome = GnomeWindows(runner, GSettings(runner), tmp_path)
    assert gnome.install()
    folder = tmp_path / "gnome-shell" / "extensions" / "chameleon@augvic"
    assert json.loads((folder / "metadata.json").read_text())["shell-version"] == ["51"]
    assert json.loads((folder / "metadata.json").read_text())["uuid"] == "chameleon@augvic"
    assert "io.github.chameleon.Windows" in (folder / "extension.js").read_text()
    assert "chameleon@augvic" in runner.gsettings_values["org.gnome.shell/enabled-extensions"]
    assert not gnome.install()


def test_the_extension_under_its_old_id_is_retired_once_the_new_one_runs(tmp_path: Path) -> None:
    state = {"value": "0.0"}
    runner = Replies({"--version": "GNOME Shell 51.2\n"})
    runner.gsettings_values["org.gnome.shell/enabled-extensions"] = "['chameleon-windows@augvic', 'other@x']"
    runner.gsettings_values["org.gnome.shell/disabled-extensions"] = "@as []"
    original = runner.run

    def run(arguments: list[str], *rest, **named) -> CommandResult:  # type: ignore[no-untyped-def]
        if arguments[:2] == ["gsettings", "list-keys"]:
            return CommandResult(0, "enabled-extensions disabled-extensions", "")
        if "org.gnome.Shell.Extensions.GetExtensionInfo" in arguments:
            return CommandResult(0, f"({{'uuid': <'chameleon@augvic'>, 'state': <{state['value']}>}},)", "")
        return original(arguments, *rest, **named)

    runner.run = run  # type: ignore[method-assign]
    old = tmp_path / "gnome-shell" / "extensions" / "chameleon-windows@augvic"
    old.mkdir(parents=True)
    (old / "metadata.json").write_text("{}")
    gnome = GnomeWindows(runner, GSettings(runner), tmp_path)
    assert gnome.install()
    # The old copy's files go at once, but it stays enabled while it is the one running, until the next login.
    assert not old.exists()
    assert "chameleon-windows@augvic" in runner.gsettings_values["org.gnome.shell/enabled-extensions"]
    state["value"] = "1.0"
    assert gnome.install()
    enabled = runner.gsettings_values["org.gnome.shell/enabled-extensions"]
    assert "chameleon-windows@augvic" not in enabled and "chameleon@augvic" in enabled and "other@x" in enabled
    assert not gnome.install()


def test_kwin_windows_are_read_from_its_window_search_and_window_info(tmp_path: Path) -> None:
    runner = Replies({
        "org.kde.krunner1.Match": "([('0_{872b9640-6e47-4c30-aa3a-5bf06ac9985c}', 'Início — Dolphin', 'org.kde.dolphin', 100, 0.8, {}), ('0_{872b9640-6e47-4c30-aa3a-5bf06ac9985c}', 'Início — Dolphin', 'org.kde.dolphin', 30, 0.5, {})],)",
        "org.kde.KWin.getWindowInfo": "({'desktopFile': <'org.kde.dolphin'>, 'desktops': <['4931f065-dedc-42fc-9ae6-d49c10694713']>, 'fullscreen': <false>, 'height': <502.0>, 'maximizeHorizontal': <0>, 'maximizeVertical': <0>, 'minimized': <false>, 'pid': <999090>, 'type': <0>, 'width': <733.0>, 'x': <183.0>, 'y': <99.0>},)",
    })
    windows = KwinWindows(runner, tmp_path).windows()
    assert windows == [OpenWindow("org.kde.dolphin", 999090, 183, 99, 733, 502, "4931f065-dedc-42fc-9ae6-d49c10694713")]
    KwinWindows(runner, tmp_path).reopen([AppRelaunch("org.kde.dolphin", "Dolphin", Path("/a/org.kde.dolphin.desktop"), ("dolphin",), tuple(windows))])
    script = (tmp_path / "chameleon-place.js").read_text()
    assert '"app": "org.kde.dolphin"' in script and '"x": 183' in script and "workspace.windowAdded.connect(place)" in script


def test_hyprland_windows_reopen_on_their_workspace_with_their_rules() -> None:
    clients = [{"class": "org.gnome.Calculator", "pid": 9, "at": [40, 50], "size": [360, 600], "workspace": {"id": 3}, "floating": True, "fullscreen": 0, "mapped": True, "hidden": False},
               {"class": "org.kde.dolphin", "pid": 10, "at": [0, 0], "size": [960, 1080], "workspace": {"id": 2}, "floating": False, "fullscreen": 0, "mapped": True, "hidden": False}]
    runner = Replies({"clients": json.dumps(clients)})
    windows = HyprlandWindows(runner).windows()
    assert [(window.app, window.workspace, window.floating) for window in windows] == [("org.gnome.Calculator", "3", True), ("org.kde.dolphin", "2", False)]
    HyprlandWindows(runner).reopen([AppRelaunch(window.app, window.app, Path("/x"), (window.app.split(".")[-1].lower(),), (window,)) for window in windows])
    executed = [call[-1] for call in runner.calls if call[:3] == ["hyprctl", "dispatch", "exec"]]
    assert executed == ["[workspace 3 silent; float; move 40 50; size 360 600] calculator", "[workspace 2 silent] dolphin"]


def test_sway_windows_are_read_from_the_tree_with_their_workspace() -> None:
    tree = {"type": "root", "nodes": [{"type": "output", "nodes": [{"type": "workspace", "name": "2: web", "nodes": [
        {"id": 41, "app_id": "org.gnome.Nautilus", "pid": 11, "rect": {"x": 0, "y": 30, "width": 960, "height": 1050}, "nodes": []}],
        "floating_nodes": [{"id": 42, "window_properties": {"class": "Pavucontrol"}, "pid": 12, "rect": {"x": 600, "y": 300, "width": 500, "height": 400}, "nodes": []}]}]}]}
    runner = Replies({"get_tree": json.dumps(tree)})
    windows = SwayWindows(runner).windows()
    assert [(window.app, window.workspace, window.floating) for window in windows] == [("org.gnome.Nautilus", "2: web", False), ("Pavucontrol", "2: web", True)]


def test_a_service_s_process_is_ended_through_systemd_so_it_is_not_restarted_in_the_old_look(tmp_path: Path) -> None:
    child = subprocess.Popen(["sleep", "30"])
    processes = tmp_path / "proc"
    folder = processes / str(child.pid)
    folder.mkdir(parents=True)
    (folder / "cgroup").write_text("0::/user.slice/user-1000.slice/user@1000.service/app.slice/gnome-software.service\n")
    runner = FakeCommandRunner()
    AppProcesses(runner, processes, os.getuid()).end([child.pid])
    child.wait()
    assert runner.calls[0] == ["systemctl", "--user", "stop", "--no-block", "gnome-software.service"]
    assert runner.calls[-1] == ["systemctl", "--user", "reset-failed", "gnome-software.service"]
    # Apps started from a menu run in a scope, and the desktop's own services are never stopped.
    for unit in ("app-gnome-org.gnome.Calculator-12.scope", "org.gnome.Shell@user.service"):
        (folder / "cgroup").write_text(f"0::/user.slice/user-1000.slice/user@1000.service/app.slice/{unit}\n")
        assert AppProcesses(runner, processes, os.getuid()).service(child.pid) == ""


class RestartingProcesses(FakeProcesses):
    """Software comes back under a new process while the change is applied, as GNOME Shell's search starts it."""

    def __init__(self, processes: Path) -> None:
        super().__init__(processes)
        self.executables = {1: "/usr/bin/gnome-software", 2: "/usr/bin/python3.14"}

    def executable(self, pid: int) -> str:
        return self.executables.get(pid, "")

    def running_executables(self, executables: set[str]) -> list[int]:
        return [pid for pid, executable in {7: "/usr/bin/gnome-software", 8: "/usr/bin/python3.14"}.items() if executable in executables]


def test_apps_started_again_while_the_change_is_applied_are_ended_before_reopening(configuration: Configuration, tmp_path: Path) -> None:
    processes = tmp_path / "proc"
    process(processes, 1, "libadwaita-1")
    process(processes, 2, "libadwaita-1")
    app_processes = RestartingProcesses(processes)
    reopen = ReopenApps(configuration, FakeOpenWindows(FakeManager([])), DesktopEntries(configuration), app_processes, [])  # type: ignore[arg-type]
    relaunches = [AppRelaunch("software", "Software", Path("/s.desktop"), ("s",), (), (1,), background=True),
                  AppRelaunch("script", "Script", Path("/p.desktop"), (), (), (2,), background=True)]
    reopen.around(relaunches, lambda: None)
    # The new Software is ended; a Python process is not taken for the Python app that was closed.
    assert app_processes.ended == [1, 2, 7]
