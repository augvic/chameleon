import os
import subprocess
from pathlib import Path

import pytest

from chameleon.configuration import Configuration
from chameleon.environment import IniEditor
from chameleon.environment.login_screen_helper import SCRIPT_PATH
from chameleon.models import Appearance, CommandResult
from chameleon.preferences import Preferences

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build
from .test_wallpaper import PNG, link_display_manager


class HelperRunner(FakeCommandRunner):
    """Runs what pkexec would run, unprivileged, against the scratch system root."""

    def __init__(self, root: Path) -> None:
        super().__init__({"gsettings", "pkexec"})
        self.root = root

    def run(
        self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None
    ) -> CommandResult:
        if arguments[0] != "pkexec":
            return super().run(arguments, extra_environment, timeout, input_text)
        self.calls.append(arguments)
        command = arguments[1:] if arguments[1] == "/bin/sh" else ["/bin/sh", *arguments[1:]]
        environment = {"PATH": os.environ["PATH"], "CHAMELEON_SYSTEM_ROOT": str(self.root)}
        done = subprocess.run(command, input=input_text or "", capture_output=True, text=True, env=environment, check=False)
        return CommandResult(done.returncode, done.stdout, done.stderr)

    def prompts(self) -> list[list[str]]:
        return [call for call in self.calls if call[0] == "pkexec"]


def login_setup(tmp_path: Path, service: str) -> tuple[Path, Configuration, HelperRunner]:
    root = tmp_path / "root"
    link_display_manager(root, service)
    home = tmp_path / "home"
    home.mkdir()
    configuration = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(tmp_path / "share"), "CHAMELEON_SYSTEM_ROOT": str(root)})
    configuration.ensure_directories()
    return root, configuration, HelperRunner(root)


def helper(root: Path, *arguments: str, input_text: str = "") -> subprocess.CompletedProcess[str]:
    environment = {"PATH": os.environ["PATH"], "CHAMELEON_SYSTEM_ROOT": str(root)}
    return subprocess.run(["/bin/sh", str(SCRIPT_PATH), *arguments], input=input_text, capture_output=True, text=True, env=environment, check=False)


def test_lightdm_background_and_cursor_are_written_once(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "lightdm")
    (root / "etc/lightdm").mkdir(parents=True)
    (root / "etc/lightdm/lightdm-gtk-greeter.conf").write_text("[greeter]\ntheme-name=Adwaita\n")
    image = configuration.home / "login.png"
    image.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    appearance.cursors.theme = "breeze_cursors"
    actions = build(configuration, runner)
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    [prompt] = runner.prompts()
    assert prompt[:3] == ["pkexec", "/bin/sh", "-c"]
    greeter = IniEditor().read(root / "etc/lightdm/lightdm-gtk-greeter.conf")["greeter"]
    assert greeter == {
        "theme-name": "Adwaita",
        "background": "/usr/share/backgrounds/chameleon/login.png",
        "cursor-theme-name": "breeze_cursors",
        "cursor-theme-size": "24",
    }
    assert (root / "usr/share/backgrounds/chameleon/login.png").read_bytes() == PNG
    assert "@define-color theme_selected_bg_color #3584e4;" in (root / "var/lib/lightdm/.config/gtk-3.0/gtk.css").read_text()

    actions.apply_appearance.execute(appearance)
    assert len(runner.prompts()) == 1


def test_gdm_gets_the_cursor_and_nearest_accent_through_a_system_dconf_database(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "gdm")
    (root / "usr/share/dconf/profile").mkdir(parents=True)
    (root / "usr/share/dconf/profile/gdm").write_text("user-db:user\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n")
    cursor = configuration.data_home / "icons" / "Bubbles"
    (cursor / "cursors").mkdir(parents=True)
    (cursor / "index.theme").write_text("[Icon Theme]\nName=Bubbles\n")
    (cursor / "cursors" / "left_ptr").write_bytes(b"Xcur")
    (cursor / "cursors" / "default").symlink_to("left_ptr")
    appearance = Appearance()
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "Bubbles"
    appearance.cursors.size = 32
    actions = build(configuration, runner)
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    assert (root / "etc/dconf/profile/gdm").read_text().splitlines() == ["user-db:user", "system-db:gdm", "file-db:/usr/share/gdm/greeter-dconf-defaults"]
    settings = (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()
    assert "accent-color='red'" in settings and "cursor-theme='Bubbles'" in settings and "cursor-size=32" in settings
    copy = root / "usr/share/icons/Bubbles"
    assert (copy / "cursors/default").read_bytes() == b"Xcur" and not (copy / "cursors/default").is_symlink()
    assert (copy / ".chameleon-copy").exists()

    appearance.colors.accent = "#2ec27e"
    actions.apply_appearance.execute(appearance)
    assert len(runner.prompts()) == 2
    assert "accent-color='green'" in (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()


def test_gdm_profile_that_already_has_a_system_database_is_left_alone(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "gdm")
    (root / "usr/share/dconf/profile").mkdir(parents=True)
    (root / "usr/share/dconf/profile/gdm").write_text("user-db:user\nsystem-db:gdm\n")
    report = build(configuration, runner).apply_appearance.execute(Appearance())
    assert not report.failures, report.failures
    assert not (root / "etc/dconf/profile/gdm").exists() and (root / "etc/dconf/db/gdm.d/90-chameleon").exists()


def test_sddm_gets_its_background_cursor_and_breeze_colors_with_the_accent(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "sddm")
    (root / "etc/sddm.conf.d").mkdir(parents=True)
    (root / "etc/sddm.conf.d/kde_settings.conf").write_text("[Theme]\nCurrent=breeze\n")
    (root / "usr/share/sddm/themes/breeze").mkdir(parents=True)
    (root / "usr/share/sddm/themes/breeze/theme.conf").write_text("[General]\nbackground=default.png\n")
    image = configuration.home / "login.png"
    image.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "breeze_cursors"
    report = build(configuration, runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    theme = IniEditor().read(root / "usr/share/sddm/themes/breeze/theme.conf.user")["General"]
    assert theme == {"background": "/usr/share/backgrounds/chameleon/login.png"}
    assert (root / "etc/sddm.conf.d/zz-chameleon.conf").read_text() == "[Theme]\nCursorTheme=breeze_cursors\nCursorSize=24\n"
    colors = IniEditor().read(root / "var/lib/sddm/.config/kdeglobals")
    assert colors["General"]["AccentColor"] == "224,27,36" and colors["General"]["ColorScheme"] == "ChameleonLogin"
    assert (root / "var/lib/sddm/.local/share/color-schemes/ChameleonLogin.colors").is_file()


def test_regreet_keeps_the_users_own_style_and_adds_the_accent(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "greetd")
    (root / "etc/greetd").mkdir(parents=True)
    (root / "etc/greetd/config.toml").write_text('[default_session]\ncommand = "cage -s -- regreet"\n')
    (root / "etc/greetd/regreet.toml").write_text('[GTK]\ntheme_name = "Adwaita"\n')
    (root / "etc/greetd/regreet.css").write_text("window { font-size: 14px; }\n")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    actions = build(configuration, runner)
    assert not actions.apply_appearance.execute(appearance).failures
    appearance.colors.accent = "#e01b24"
    assert not actions.apply_appearance.execute(appearance).failures
    style = (root / "etc/greetd/regreet.css").read_text()
    assert style.startswith("window { font-size: 14px; }\n\n/* >>> chameleon >>> */")
    assert style.count(">>> chameleon >>>") == 1 and "@define-color accent_bg_color #e01b24;" in style
    assert IniEditor().read(root / "etc/greetd/regreet.toml")["GTK"] == {"theme_name": '"Adwaita"', "cursor_theme_name": '"breeze_cursors"'}


def test_lightdm_slick_greeter_settings_go_to_the_greeter_users_home(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "lightdm")
    (root / "etc/lightdm").mkdir(parents=True)
    (root / "etc/lightdm/lightdm.conf").write_text("[Seat:*]\ngreeter-session=lightdm-slick-greeter\n")
    (root / "etc/passwd").write_text("lightdm:x:620:620:Light Display Manager:/srv/lightdm:/usr/bin/nologin\n")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    assert not build(configuration, runner).apply_appearance.execute(appearance).failures
    assert (root / "srv/lightdm/.config/gtk-3.0/gtk.css").is_file()
    assert IniEditor().read(root / "etc/lightdm/slick-greeter.conf")["Greeter"] == {"cursor-theme-name": "breeze_cursors", "cursor-theme-size": "24"}


@pytest.mark.parametrize(
    ("arguments", "input_text"),
    [
        (["--cursor-theme", "../../etc"], ""),
        (["--cursor-theme", "Bibata\n[Theme]"], ""),
        (["--cursor-size", "24; rm -rf /"], ""),
        (["--accent", "red"], ""),
        (["--sddm-theme", "breeze/../../etc"], ""),
        (["--manager", "sddm", "--sddm-colors"], "[General]\nDisplayCommand=/bin/sh -c evil\n"),
    ],
)
def test_helper_refuses_anything_but_plain_values(tmp_path: Path, arguments: list[str], input_text: str) -> None:
    root = tmp_path / "root"
    root.mkdir()
    base = ["--manager", "gdm", "--accent", "#3584e4", "--accent-foreground", "#ffffff", "--gnome-accent", "blue"]
    done = helper(root, "apply", *base, *arguments, input_text=input_text)
    assert done.returncode != 0
    assert not (root / "etc").exists()


def test_helper_only_copies_real_pictures(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    script = tmp_path / "evil.png"
    script.write_text("#!/bin/sh\necho owned\n")
    base = ["--manager", "regreet", "--accent", "#3584e4", "--accent-foreground", "#ffffff", "--gnome-accent", "blue"]
    done = helper(root, "apply", *base, "--image", str(script))
    assert done.returncode != 0 and "PNG, JPEG or WebP" in done.stderr
    assert not list((root / "usr/share/backgrounds/chameleon").glob("login*"))


def test_permission_is_given_once_then_used_without_a_password_and_taken_back(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "gdm")
    actions = build(configuration, runner)
    appearance = Appearance()
    assert actions.update_login_screen.needs_password(appearance)
    assert actions.allow_unattended_login_screen.execute(True)
    rule = (root / "etc/polkit-1/rules.d/50-chameleon-login-screen.rules").read_text()
    assert '"/usr/local/libexec/chameleon-login-screen"' in rule and "subject.active" in rule
    assert (root / "usr/local/libexec/chameleon-login-screen").read_text() == SCRIPT_PATH.read_text()
    assert Preferences(configuration).login_screen_unattended()
    assert not actions.update_login_screen.needs_password(appearance)

    assert actions.update_login_screen.execute(appearance).succeeded
    assert runner.prompts()[-1][:2] == ["pkexec", str(root / "usr/local/libexec/chameleon-login-screen")]

    actions.allow_unattended_login_screen.execute(False)
    assert not (root / "usr/local/libexec/chameleon-login-screen").exists()
    assert not (root / "etc/polkit-1/rules.d/50-chameleon-login-screen.rules").exists()


def test_allowed_but_missing_helper_is_installed_with_the_same_password(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "gdm")
    Preferences(configuration).set_login_screen_unattended(True)
    actions = build(configuration, runner)
    assert actions.update_login_screen.needs_password(Appearance())
    assert actions.update_login_screen.execute(Appearance()).succeeded
    [prompt] = runner.prompts()
    assert prompt[:3] == ["pkexec", "/bin/sh", "-c"] and "CHAMELEON_RULE_END" in prompt[3]
    assert (root / "etc/dconf/db/gdm.d/90-chameleon").is_file() and (root / "usr/local/libexec/chameleon-login-screen").is_file()


def test_profile_switcher_can_leave_the_login_screen_for_later(tmp_path: Path) -> None:
    _, configuration, runner = login_setup(tmp_path, "gdm")
    build(configuration, runner).apply_appearance.execute(Appearance(), skipping=frozenset({"login_screen"}))
    assert not runner.prompts()
