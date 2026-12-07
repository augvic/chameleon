from pathlib import Path

from chameleon.configuration import Configuration

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build

TEMPLATE = "[Desktop Entry]\nType=Application\nName=Chameleon\nExec=chameleon\nIcon=io.github.chameleon\n"


def appimage_configuration(tmp_path: Path, appimage: Path) -> Configuration:
    appdir = tmp_path / "mount"
    appdir.mkdir(exist_ok=True)
    (appdir / "io.github.chameleon.desktop").write_text(TEMPLATE)
    (appdir / "io.github.chameleon.png").write_bytes(b"png")
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    values = {"HOME": str(home), "XDG_DATA_DIRS": str(tmp_path / "share"), "APPIMAGE": str(appimage), "APPDIR": str(appdir)}
    configuration = Configuration({**values, "CHAMELEON_SYSTEM_ROOT": str(tmp_path / "root")})
    configuration.ensure_directories()
    return configuration


def test_menu_entry_icon_and_shortcut_follow_the_running_appimage(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    command_runner.programs.update({"update-desktop-database", "kbuildsycoca6"})
    configuration = appimage_configuration(tmp_path, Path("/home/me/My Apps/Chameleon-0.3.0-x86_64.AppImage"))
    action = build(configuration, command_runner).integrate_desktop
    changed = action.execute()
    assert len(changed) == 3
    entry = (configuration.data_home / "applications" / "io.github.chameleon.desktop").read_text().splitlines()
    assert 'Exec="/home/me/My Apps/Chameleon-0.3.0-x86_64.AppImage"' in entry
    assert "TryExec=/home/me/My Apps/Chameleon-0.3.0-x86_64.AppImage" in entry and "Icon=io.github.chameleon" in entry
    assert (configuration.data_home / "icons/hicolor/256x256/apps/io.github.chameleon.png").read_bytes() == b"png"
    assert ["kbuildsycoca6"] in command_runner.calls
    autostart = (configuration.config_home / "autostart" / "io.github.chameleon.switcher.desktop").read_text()
    assert "'/home/me/My Apps/Chameleon-0.3.0-x86_64.AppImage' --switcher-daemon" in autostart

    calls = len(command_runner.calls)
    assert action.execute() == []
    assert len(command_runner.calls) == calls

    moved = appimage_configuration(tmp_path, Path("/opt/Chameleon-0.4.0-x86_64.AppImage"))
    changed = build(moved, command_runner).integrate_desktop.execute()
    assert any("menu entry" in item for item in changed) and any("shortcut" in item for item in changed)
    assert "Exec=/opt/Chameleon-0.4.0-x86_64.AppImage" in (moved.data_home / "applications" / "io.github.chameleon.desktop").read_text()


def test_running_from_source_leaves_the_menu_entry_alone(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    action = build(configuration, command_runner).integrate_desktop
    assert not action.runs_from_appimage()
    action.execute()
    assert not (configuration.data_home / "applications" / "io.github.chameleon.desktop").exists()
