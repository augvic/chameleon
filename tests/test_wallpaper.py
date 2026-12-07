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


def test_detects_each_login_service(tmp_path: Path) -> None:
    gdm = tmp_path / "gdm"
    link_display_manager(gdm, "gdm")
    detected = DisplayManagerDetector(gdm).detect()
    assert not detected.supports_background and detected.supports_appearance

    sddm = tmp_path / "sddm"
    link_display_manager(sddm, "sddm")
    (sddm / "etc/sddm.conf.d").mkdir(parents=True)
    (sddm / "etc/sddm.conf.d/kde_settings.conf").write_text("[Theme]\nCurrent=breeze\n")
    (sddm / "usr/share/sddm/themes/breeze").mkdir(parents=True)
    (sddm / "usr/share/sddm/themes/breeze/theme.conf").write_text("[General]\nbackground=default.png\n")
    detected = DisplayManagerDetector(sddm).detect()
    assert detected.supports_background and detected.config_path == sddm / "usr/share/sddm/themes/breeze/theme.conf.user"

    lightdm = tmp_path / "lightdm"
    link_display_manager(lightdm, "lightdm")
    (lightdm / "etc/lightdm").mkdir(parents=True)
    (lightdm / "etc/lightdm/lightdm.conf").write_text("[Seat:*]\ngreeter-session=lightdm-slick-greeter\n")
    assert DisplayManagerDetector(lightdm).detect().config_path == lightdm / "etc/lightdm/slick-greeter.conf"

    greetd = tmp_path / "greetd"
    link_display_manager(greetd, "greetd")
    (greetd / "etc/greetd").mkdir(parents=True)
    (greetd / "etc/greetd/config.toml").write_text('[default_session]\ncommand = "tuigreet --cmd sway"\n')
    assert not DisplayManagerDetector(greetd).detect().supports_background

    assert DisplayManagerDetector(tmp_path / "nothing").detect().label == "Not detected"


def test_wallpaper_reaches_desktop_lock_screen_and_compositors(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    image = configuration.home / "beach.png"
    lock = configuration.home / "night.png"
    image.write_bytes(PNG)
    lock.write_bytes(PNG)
    hyprlock = configuration.config_home / "hypr" / "hyprlock.conf"
    hyprlock.parent.mkdir(parents=True)
    hyprlock.write_text("input-field {\n}\n")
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
    assert f"wallpaper = , contain:{image}" in (configuration.config_home / "hypr" / "hyprpaper.conf").read_text()
    assert f"path = {lock}" in hyprlock.read_text() and "input-field" in hyprlock.read_text()
    assert f"image={lock}" in (configuration.config_home / "swaylock" / "config").read_text()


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


def test_sway_cursor_changes_live_and_keeps_the_wallpaper_block(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    home = tmp_path / "home"
    home.mkdir()
    configuration = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(tmp_path / "share"), "XDG_CURRENT_DESKTOP": "sway", "CHAMELEON_SYSTEM_ROOT": str(tmp_path / "root")})
    configuration.ensure_directories()
    sway = configuration.config_home / "sway" / "config"
    sway.parent.mkdir(parents=True)
    sway.write_text("bindsym $mod+Return exec foot\n")
    image = home / "beach.png"
    image.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    appearance.cursors.theme = "Bibata"
    appearance.cursors.size = 32
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    text = sway.read_text()
    assert "bindsym $mod+Return exec foot" in text and f'output * bg "{image}"' in text and "seat * xcursor_theme Bibata 32" in text
    assert ["swaymsg", "seat", "*", "xcursor_theme", "Bibata", "32"] in command_runner.calls
