import os
import subprocess
import time
from pathlib import Path

from chameleon.backends.kde_applications.open_dolphin import REOPEN_SCRIPT, OpenDolphin
from chameleon.environment import IniEditor
from chameleon.models import CommandResult


class DolphinBus:
    """A session bus with Dolphin processes: each one leaves the bus and exits when its window is asked to quit."""

    def __init__(self, processes: Path, windows: dict[int, bool], lingering: bool = False) -> None:
        self.processes = processes
        self.windows = dict(windows)
        self.lingering = lingering
        self.calls: list[list[str]] = []
        self.spawned: list[list[str]] = []
        for pid in windows:
            (processes / str(pid)).mkdir(parents=True)

    def exists(self, program: str) -> bool:
        return True

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        self.calls.append(arguments)
        if "org.freedesktop.DBus.ListNames" in arguments:
            names = ", ".join(f"'org.kde.dolphin-{pid}'" for pid in self.windows)
            return CommandResult(0, f"(['org.freedesktop.DBus', {names}],)", "")
        pid = int(arguments[arguments.index("--dest") + 1].rsplit("-", 1)[1])
        if arguments[1] == "introspect":
            return CommandResult(0, "interface org.kde.dolphin.MainWindow {" if self.windows[pid] else "", "")
        del self.windows[pid]
        if not self.lingering:
            (self.processes / str(pid)).rmdir()
        return CommandResult(0, "()", "")

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        self.spawned.append(arguments)


def open_dolphin(tmp_path: Path, bus: DolphinBus, settings: str = "") -> OpenDolphin:
    dolphinrc = tmp_path / "dolphinrc"
    dolphinrc.write_text(settings)
    return OpenDolphin(bus, IniEditor(), dolphinrc, tmp_path / "proc")  # type: ignore[arg-type]


def test_open_windows_are_closed_and_a_waiter_starts_dolphin_once_they_are_gone(tmp_path: Path) -> None:
    bus = DolphinBus(tmp_path / "proc", {101: True, 202: True}, lingering=True)
    assert open_dolphin(tmp_path, bus).reopen()
    quits = [call for call in bus.calls if "org.kde.dolphin.MainWindow.quit" in call]
    assert len(quits) == 2
    assert bus.spawned == [["sh", "-c", REOPEN_SCRIPT, "chameleon-reopen-dolphin", str(tmp_path / "proc"), "101", "202"]]


def test_the_waiter_starts_dolphin_only_after_the_old_processes_end(tmp_path: Path) -> None:
    processes = tmp_path / "proc"
    (processes / "101").mkdir(parents=True)
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    marker = tmp_path / "started"
    (bin_folder / "dolphin").write_text(f"#!/bin/sh\ntouch {marker}\n")
    (bin_folder / "dolphin").chmod(0o755)
    environment = {"PATH": f"{bin_folder}:{os.environ['PATH']}"}
    waiter = subprocess.Popen(["sh", "-c", REOPEN_SCRIPT, "chameleon-reopen-dolphin", str(processes), "101"], env=environment)
    time.sleep(0.6)
    assert not marker.exists()
    (processes / "101").rmdir()
    assert waiter.wait(timeout=5) == 0
    assert marker.exists()


def test_dolphin_without_a_window_is_left_alone(tmp_path: Path) -> None:
    bus = DolphinBus(tmp_path / "proc", {101: False})
    assert not open_dolphin(tmp_path, bus).reopen()
    assert bus.spawned == [] and not any("org.kde.dolphin.MainWindow.quit" in call for call in bus.calls)


def test_nothing_is_closed_when_dolphin_would_not_bring_its_tabs_back(tmp_path: Path) -> None:
    bus = DolphinBus(tmp_path / "proc", {101: True})
    assert not open_dolphin(tmp_path, bus, "[General]\nRememberOpenedTabs=false\n").reopen()
    assert bus.spawned == [] and len(bus.calls) == 0


def test_dolphin_is_reopened_when_the_color_scheme_changes_too(configuration, command_runner, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from chameleon.backends.kde_applications.open_dolphin import OpenDolphin as Reopener
    from chameleon.models import Appearance

    from .test_apply_and_restore import build, write_breeze_schemes

    reopened: list[bool] = []
    monkeypatch.setattr(Reopener, "reopen", lambda self: reopened.append(True) or True)
    write_breeze_schemes(configuration)
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeDark"
    actions.apply_appearance.execute(appearance)
    first = len(reopened)
    actions.apply_appearance.execute(appearance)
    assert len(reopened) == first
    appearance.themes.color_scheme = "BreezeLight"
    actions.apply_appearance.execute(appearance)
    assert len(reopened) == first + 1
