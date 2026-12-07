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


def staged_file(configuration: Configuration, name: str) -> Path:
    return next((configuration.application_data / "staging").glob(f"*-{name}"))


def login_configuration(tmp_path: Path, service: str) -> tuple[Path, Configuration]:
    root = tmp_path / "root"
    link_display_manager(root, service)
    home = tmp_path / "home"
    home.mkdir()
    configuration = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(tmp_path / "share"), "CHAMELEON_SYSTEM_ROOT": str(root)})
    configuration.ensure_directories()
    return root, configuration


def admin_prompts(command_runner: FakeCommandRunner) -> list[str]:
    return [call[3] for call in command_runner.calls if call[0] == "pkexec"]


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


def test_login_screen_is_installed_once_with_one_admin_prompt(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root = tmp_path / "root"
    link_display_manager(root, "lightdm")
    (root / "etc/lightdm").mkdir(parents=True)
    (root / "etc/lightdm/lightdm-gtk-greeter.conf").write_text("[greeter]\ntheme-name=Adwaita\n")
    home = tmp_path / "home"
    home.mkdir()
    configuration = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(tmp_path / "share"), "CHAMELEON_SYSTEM_ROOT": str(root)})
    configuration.ensure_directories()
    command_runner.programs.add("pkexec")
    image = home / "login.png"
    image.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    actions = build(configuration, command_runner)
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    prompts = [call for call in command_runner.calls if call[0] == "pkexec"]
    assert len(prompts) == 1
    assert f"{root}/usr/share/backgrounds/chameleon/login.png" in prompts[0][3]
    assert f"{root}/etc/lightdm/lightdm-gtk-greeter.conf" in prompts[0][3]
    staged = IniEditor().read(staged_file(configuration, "lightdm-gtk-greeter.conf"))["greeter"]
    assert staged == {"theme-name": "Adwaita", "background": f"{root}/usr/share/backgrounds/chameleon/login.png"}

    actions.apply_appearance.execute(appearance)
    assert len([call for call in command_runner.calls if call[0] == "pkexec"]) == 1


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


def test_gdm_gets_the_cursor_and_nearest_accent_through_a_system_dconf_database(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root, configuration = login_configuration(tmp_path, "gdm")
    (root / "usr/share/dconf/profile").mkdir(parents=True)
    (root / "usr/share/dconf/profile/gdm").write_text("user-db:user\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n")
    cursor = configuration.data_home / "icons" / "Bubbles"
    (cursor / "cursors").mkdir(parents=True)
    (cursor / "index.theme").write_text("[Icon Theme]\nName=Bubbles\n")
    command_runner.programs.add("pkexec")
    appearance = Appearance()
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "Bubbles"
    appearance.cursors.size = 32
    actions = build(configuration, command_runner)
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    [script] = admin_prompts(command_runner)
    assert f"{root}/etc/dconf/profile/gdm" in script and script.endswith("dconf update")
    assert f"cp -a --no-preserve=ownership {cursor}/. {root}/usr/share/icons/Bubbles/" in script
    profile = staged_file(configuration, "gdm").read_text().splitlines()
    assert profile == ["user-db:user", "system-db:gdm", "file-db:/usr/share/gdm/greeter-dconf-defaults"]
    settings = staged_file(configuration, "90-chameleon").read_text()
    assert "accent-color='red'" in settings and "cursor-theme='Bubbles'" in settings and "cursor-size=32" in settings

    actions.apply_appearance.execute(appearance)
    assert len(admin_prompts(command_runner)) == 1
    appearance.colors.accent = "#2ec27e"
    actions.apply_appearance.execute(appearance)
    assert len(admin_prompts(command_runner)) == 2
    assert "accent-color='green'" in staged_file(configuration, "90-chameleon").read_text()


def test_gdm_profile_that_already_has_a_system_database_is_left_alone(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root, configuration = login_configuration(tmp_path, "gdm")
    (root / "usr/share/dconf/profile").mkdir(parents=True)
    (root / "usr/share/dconf/profile/gdm").write_text("user-db:user\nsystem-db:gdm\n")
    command_runner.programs.add("pkexec")
    build(configuration, command_runner).apply_appearance.execute(Appearance())
    [script] = admin_prompts(command_runner)
    assert "etc/dconf/profile/gdm" not in script and "etc/dconf/db/gdm.d/90-chameleon" in script


def test_sddm_gets_the_cursor_and_breeze_colors_with_the_accent(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root, configuration = login_configuration(tmp_path, "sddm")
    (root / "etc/sddm.conf.d").mkdir(parents=True)
    (root / "etc/sddm.conf.d/kde_settings.conf").write_text("[Theme]\nCurrent=breeze\n")
    (root / "usr/share/sddm/themes/breeze").mkdir(parents=True)
    (root / "usr/share/sddm/themes/breeze/theme.conf").write_text("[General]\nbackground=default.png\n")
    command_runner.programs.add("pkexec")
    appearance = Appearance()
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "breeze_cursors"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    [script] = admin_prompts(command_runner)
    home = root / "var/lib/sddm"
    assert f"chown sddm: {home}/.config/kdeglobals {home}/.config" in script
    assert staged_file(configuration, "zz-chameleon.conf").read_text() == "[Theme]\nCursorTheme=breeze_cursors\nCursorSize=24\n"
    colors = IniEditor().read(staged_file(configuration, "kdeglobals"))
    assert colors["General"]["AccentColor"] == "224,27,36" and colors["General"]["ColorScheme"] == "ChameleonLogin"
    assert "usr/share/icons" not in script


def test_regreet_keeps_the_users_own_style_and_adds_the_accent(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root, configuration = login_configuration(tmp_path, "greetd")
    (root / "etc/greetd").mkdir(parents=True)
    (root / "etc/greetd/config.toml").write_text('[default_session]\ncommand = "cage -s -- regreet"\n')
    (root / "etc/greetd/regreet.toml").write_text('[GTK]\ntheme_name = "Adwaita"\n')
    (root / "etc/greetd/regreet.css").write_text("window { font-size: 14px; }\n")
    command_runner.programs.add("pkexec")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    style = staged_file(configuration, "regreet.css").read_text()
    assert style.startswith("window { font-size: 14px; }") and "@define-color accent_bg_color #3584e4;" in style
    assert IniEditor().read(staged_file(configuration, "regreet.toml"))["GTK"]["cursor_theme_name"] == '"breeze_cursors"'


def test_lightdm_greeter_reads_the_accent_from_its_users_gtk_stylesheet(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    root, configuration = login_configuration(tmp_path, "lightdm")
    (root / "etc/lightdm").mkdir(parents=True)
    (root / "etc/lightdm/lightdm.conf").write_text("[Seat:*]\ngreeter-session=lightdm-slick-greeter\n")
    (root / "etc/passwd").write_text("lightdm:x:620:620:Light Display Manager:/srv/lightdm:/usr/bin/nologin\n")
    command_runner.programs.add("pkexec")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    [script] = admin_prompts(command_runner)
    home = root / "srv/lightdm"
    assert f"chown lightdm: {home}/.config/gtk-3.0/gtk.css {home}/.config/gtk-3.0 {home}/.config" in script
    assert "@define-color theme_selected_bg_color #3584e4;" in staged_file(configuration, "gtk.css").read_text()
    greeter = IniEditor().read(staged_file(configuration, "slick-greeter.conf"))["Greeter"]
    assert greeter == {"cursor-theme-name": "breeze_cursors", "cursor-theme-size": "24"}


def test_profile_switcher_leaves_the_login_screen_alone(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    _, configuration = login_configuration(tmp_path, "gdm")
    command_runner.programs.add("pkexec")
    build(configuration, command_runner).apply_appearance.execute(Appearance(), skipping=frozenset({"login_screen"}))
    assert not admin_prompts(command_runner)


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
