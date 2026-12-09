from pathlib import Path

from chameleon.configuration import Configuration
from chameleon.environment import DisplayManagerDetector, IniEditor
from chameleon.models import Appearance

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def link_display_manager(root: Path, service: str) -> None:
    unit = root / "etc/systemd/system/display-manager.service"
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.symlink_to(f"/usr/lib/systemd/system/{service}.service")


def test_only_gdm_is_dressed(tmp_path: Path) -> None:
    gdm = tmp_path / "gdm"
    link_display_manager(gdm, "gdm")
    detected = DisplayManagerDetector(gdm).detect()
    assert detected.key == "gdm" and not detected.supports_background and detected.supports_appearance
    sddm = tmp_path / "sddm"
    link_display_manager(sddm, "sddm")
    assert not DisplayManagerDetector(sddm).detect().supports_appearance
    assert DisplayManagerDetector(tmp_path / "nothing").detect().label == "Not detected"


def test_wallpaper_reaches_gnome_s_desktop_and_lock_screen(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    image = configuration.home / "beach.png"
    lock = configuration.home / "night.png"
    image.write_bytes(PNG)
    lock.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    appearance.wallpaper.lock_screen = str(lock)
    appearance.wallpaper.fit = "scaled"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    values = command_runner.gsettings_values
    assert values["org.gnome.desktop.background/picture-uri"] == f"'{image.as_uri()}'"
    assert values["org.gnome.desktop.background/picture-options"] == "'scaled'"
    assert values["org.gnome.desktop.screensaver/picture-uri"] == f"'{lock.as_uri()}'"


def test_background_changes_in_one_transaction_and_unchanged_keys_are_left_alone(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    image = configuration.home / "beach.png"
    image.write_bytes(PNG)
    command_runner.programs.add("dconf")
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    actions = build(configuration, command_runner)
    actions.apply_appearance.execute(appearance)
    loads = [call for call in command_runner.calls if call[:2] == ["dconf", "load"]]
    assert [call[2] for call in loads] == ["/org/gnome/desktop/background/", "/org/gnome/desktop/screensaver/"]
    assert not any(call[:2] == ["gsettings", "set"] and call[2].startswith("org.gnome.desktop.") and "picture-uri" in call for call in command_runner.calls)

    command_runner.gsettings_values["org.gnome.desktop.interface/gtk-theme"] = "'Adwaita'"
    before = len([call for call in command_runner.calls if call[:2] == ["gsettings", "set"] and call[3] == "gtk-theme"])
    actions.apply_appearance.execute(appearance)
    after = len([call for call in command_runner.calls if call[:2] == ["gsettings", "set"] and call[3] == "gtk-theme"])
    assert before == after
