import os
import subprocess
import tomllib
from pathlib import Path

import pytest

from chameleon.backends.login_screen.system_font import SystemFont
from chameleon.configuration import Configuration
from chameleon.environment import IniEditor
from chameleon.environment.login_screen_helper import SCRIPT_PATH
from chameleon.models import Appearance, CommandResult, FontSpec
from chameleon.preferences import Preferences

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build, write_breeze_schemes
from .test_wallpaper import PNG, link_display_manager


class HelperRunner(FakeCommandRunner):
    """Runs what pkexec would run, unprivileged, against the scratch system root."""

    def __init__(self, root: Path) -> None:
        super().__init__({"gsettings", "pkexec"})
        self.root = root
        self.fonts: list[tuple[str, Path]] = []

    def run(
        self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None
    ) -> CommandResult:
        if arguments[0] == "fc-list":
            return CommandResult(0, "".join(f"{family}\t{path}\n" for family, path in self.fonts), "")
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
    appearance.icons.theme = "Papirus-Dark"
    appearance.fonts.interface = FontSpec("Inter", 12)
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
        "font-name": "Inter 12",
        "icon-theme-name": "Papirus-Dark",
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
    icons = configuration.data_home / "icons" / "MyIcons"
    (icons / "48x48/places").mkdir(parents=True)
    (icons / "index.theme").write_text("[Icon Theme]\nName=MyIcons\nInherits=Parent\nDirectories=48x48/places\n"
                                     "[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n")
    folder = icons / "48x48/places/folder.svg"
    folder.write_text('<svg><path fill="#5294e2"/></svg>')
    parent = icons.with_name("Parent")
    parent.mkdir()
    (parent / "index.theme").write_text("[Icon Theme]\nName=Parent\n")
    appearance = Appearance()
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "Bubbles"
    appearance.cursors.size = 32
    appearance.icons.theme = "MyIcons"
    appearance.fonts.interface = FontSpec("O'Brien", 10.5)
    actions = build(configuration, runner)
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    assert (root / "etc/dconf/profile/gdm").read_text().splitlines() == ["user-db:user", "system-db:gdm", "file-db:/usr/share/gdm/greeter-dconf-defaults"]
    settings = (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()
    assert "accent-color='red'" in settings and "cursor-theme='Bubbles'" in settings and "cursor-size=32" in settings
    assert "icon-theme='MyIcons'" in settings and "font-name='O\\'Brien 10.5'" in settings
    assert "color-scheme='prefer-light'" in settings
    assert (root / "usr/share/icons/MyIcons/48x48/places/folder.svg").read_bytes() == folder.read_bytes()
    assert (root / "usr/share/icons/Parent/index.theme").is_file()
    configuration.data_dirs.append(root / "usr/share")
    assert not actions.update_login_screen.needs_password(appearance)
    copy = root / "usr/share/icons/Bubbles"
    assert (copy / "cursors/default").read_bytes() == b"Xcur" and not (copy / "cursors/default").is_symlink()
    assert (copy / ".chameleon-copy").exists()

    appearance.fonts.interface.size = 12
    assert actions.update_login_screen.needs_password(appearance)
    assert actions.update_login_screen.execute(appearance).succeeded
    assert len(runner.prompts()) == 2
    assert "font-name='O\\'Brien 12'" in (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()
    appearance.icons.theme = "Papirus-Dark"
    assert actions.update_login_screen.needs_password(appearance)
    assert actions.update_login_screen.execute(appearance).succeeded
    assert "icon-theme='Papirus-Dark'" in (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()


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
    (root / "etc/sddm.conf").write_text("[Theme]\nFont=\n")
    theme_dir = root / "usr/share/sddm/themes/breeze"
    theme_dir.mkdir(parents=True)
    (theme_dir / "metadata.desktop").write_text("[SddmGreeterTheme]\nConfigFile=custom.conf\n")
    (theme_dir / "custom.conf").write_text("[General]\nbackground=default.png\n")
    image = configuration.home / "login.png"
    image.write_bytes(PNG)
    appearance = Appearance()
    appearance.wallpaper.desktop = str(image)
    appearance.colors.accent = "#e01b24"
    appearance.cursors.theme = "breeze_cursors"
    appearance.icons.theme = "Papirus-Dark"
    appearance.fonts.interface = FontSpec("Inter", 12)
    report = build(configuration, runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    theme = IniEditor().read(theme_dir / "custom.conf.user")["General"]
    assert theme == {"background": "/usr/share/backgrounds/chameleon/login.png", "iconTheme": "Papirus-Dark"}
    font = "Inter,12,-1,5,50,0,0,0,0,0"
    assert IniEditor().read(root / "etc/sddm.conf.d/zz-chameleon.conf")["Theme"] == {
        "CursorTheme": "breeze_cursors", "CursorSize": "24", "Font": font,
    }
    assert IniEditor().read(root / "etc/sddm.conf")["Theme"]["Font"] == font
    colors = IniEditor().read(root / "var/lib/sddm/.config/kdeglobals")
    assert colors["General"]["AccentColor"] == "224,27,36" and colors["General"]["ColorScheme"] == "ChameleonLogin"
    assert colors["General"]["font"] == font and colors["Icons"]["Theme"] == "Papirus-Dark"
    assert (root / "var/lib/sddm/.local/share/color-schemes/ChameleonLogin.colors").is_file()


def test_regreet_keeps_the_users_own_style_and_adds_the_accent(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "greetd")
    (root / "etc/greetd").mkdir(parents=True)
    (root / "etc/greetd/config.toml").write_text('[default_session]\ncommand = "cage -s -- regreet"\n')
    (root / "etc/greetd/regreet.toml").write_text('[GTK] # Appearance\ntheme_name = "Adwaita"\n')
    (root / "etc/greetd/regreet.css").write_text("window { font-size: 14px; }\n")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    appearance.icons.theme = "Papirus-Dark"
    appearance.fonts.interface = FontSpec('My "Font" \\ Alt', 14)
    actions = build(configuration, runner)
    assert not actions.apply_appearance.execute(appearance).failures
    appearance.colors.accent = "#e01b24"
    assert not actions.apply_appearance.execute(appearance).failures
    style = (root / "etc/greetd/regreet.css").read_text()
    assert style.startswith("window { font-size: 14px; }\n\n/* >>> chameleon >>> */")
    assert style.count(">>> chameleon >>>") == 1 and "@define-color accent_bg_color #e01b24;" in style
    config = tomllib.loads((root / "etc/greetd/regreet.toml").read_text())["GTK"]
    assert config == {"theme_name": "Adwaita", "cursor_theme_name": "breeze_cursors", "icon_theme_name": "Papirus-Dark",
                      "font_name": 'My "Font" \\ Alt 14', "application_prefer_dark_theme": False}


def test_lightdm_slick_greeter_settings_go_to_the_greeter_users_home(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "lightdm")
    (root / "usr/share/lightdm/lightdm.conf.d").mkdir(parents=True)
    (root / "usr/share/lightdm/lightdm.conf.d/60-slick.conf").write_text("[Seat:*]\ngreeter-session=lightdm-slick-greeter\n")
    (root / "etc/passwd").write_text("lightdm:x:620:620:Light Display Manager:/srv/lightdm:/usr/bin/nologin\n")
    appearance = Appearance()
    appearance.cursors.theme = "breeze_cursors"
    appearance.icons.theme = "Papirus-Dark"
    appearance.fonts.interface = FontSpec("Inter", 12)
    assert not build(configuration, runner).apply_appearance.execute(appearance).failures
    assert (root / "srv/lightdm/.config/gtk-3.0/gtk.css").is_file()
    assert IniEditor().read(root / "etc/lightdm/slick-greeter.conf")["Greeter"] == {
        "cursor-theme-name": "breeze_cursors", "cursor-theme-size": "24", "icon-theme-name": "Papirus-Dark", "font-name": "Inter 12",
        "theme-name": "Adwaita",
    }


@pytest.mark.parametrize(
    ("arguments", "input_text"),
    [
        (["--cursor-theme", "../../etc"], ""),
        (["--cursor-theme", "Bibata\n[Theme]"], ""),
        (["--cursor-size", "24; rm -rf /"], ""),
        (["--icon-theme", "../../etc"], ""),
        (["--font-name", "Inter 12\n[Extra]"], ""),
        (["--accent", "red"], ""),
        (["--sddm-theme", "breeze/../../etc"], ""),
        (["--manager", "sddm", "--sddm-colors"], "[General]\nDisplayCommand=/bin/sh -c evil\n"),
        (["--color-scheme", "light; rm -rf /"], ""),
        (["--gdm-colors", "#10202a,#162c38"], ""),
        (["--gdm-colors", "#10202a,#162c38,#22394a,#2b4557,#e6f2f5,red/g;s/x/y"], ""),
        (["--gtk-colors"], "@define-color window_bg_color #222226;\n"),
        (["--manager", "regreet", "--gtk-colors"], "@define-color window_bg_color #222226;\nwindow { background: url('file:///etc/shadow'); }\n"),
        (["--manager", "regreet", "--gtk-colors"], "@import url('file:///tmp/evil.css');\n"),
        (["--manager", "regreet", "--gtk-colors"], ":root { --window-bg-color: red; }\n"),
        (["--manager", "sddm", "--sddm-colors", "--gtk-colors"], "[Colors:Window]\nBackgroundNormal=1,2,3\n"),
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


def test_greeter_fonts_use_the_selected_family_and_ignore_previous_copies(tmp_path: Path) -> None:
    root, configuration, runner = login_setup(tmp_path, "gdm")
    runner.programs.add("fc-list")
    local = configuration.data_home / "fonts/Local.otf"
    copied = root / "usr/local/share/fonts/chameleon-login/copied.otf"
    system = root / "usr/share/fonts/System.otf"
    for path in (local, copied, system):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    runner.fonts = [("Example,Example Alias", local), ("Example", copied), ("Another", system)]
    fonts = SystemFont(configuration, runner)
    assert fonts.files_to_copy("Example Alias") == [local]
    assert fonts.files_to_copy("Another") == []
    assert fonts.files_to_copy("Missing") == []
    assert fonts.files_to_copy("Example") == [local]


def test_helper_refuses_to_install_an_invalid_font(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    font = tmp_path / "Invalid.ttf"
    font.write_bytes(b"not a font")
    result = helper(root, "apply", "--manager", "gdm", "--accent", "#3584e4", "--accent-foreground", "#ffffff",
                    "--gnome-accent", "blue", "--copy-font", str(font))
    assert result.returncode != 0 and "TrueType or OpenType" in result.stderr
    assert not (root / "etc/dconf").exists()
    assert not list((root / "usr/local/share/fonts/chameleon-login").iterdir())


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


def test_the_color_scheme_reaches_every_login_screen(tmp_path: Path) -> None:
    """A dark KDE scheme: ReGreet gets its colors and the dark style, SDDM the scheme itself, GDM the dark style."""

    def setup(folder: Path, service: str) -> tuple[Path, Configuration, HelperRunner]:
        folder.mkdir(exist_ok=True)
        found = login_setup(folder, service)
        found[1].data_dirs[0].mkdir(parents=True, exist_ok=True)
        write_breeze_schemes(found[1])
        return found

    root, configuration, runner = setup(tmp_path, "greetd")
    (root / "etc/greetd").mkdir(parents=True)
    (root / "etc/greetd/config.toml").write_text('[default_session]\ncommand = "cage -s -- regreet"\n')
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeDark"
    assert not build(configuration, runner).apply_appearance.execute(appearance).failures
    style = (root / "etc/greetd/regreet.css").read_text()
    assert "@define-color window_bg_color #202326;" in style and "--window-bg-color: #202326;" in style
    assert tomllib.loads((root / "etc/greetd/regreet.toml").read_text())["GTK"]["application_prefer_dark_theme"] is True

    root, configuration, runner = setup(tmp_path / "sddm", "sddm")
    assert not build(configuration, runner).apply_appearance.execute(appearance).failures
    colors = IniEditor().read(root / "var/lib/sddm/.config/kdeglobals")
    assert colors["Colors:Window"]["BackgroundNormal"] == "32,35,38"

    root, configuration, runner = setup(tmp_path / "gdm", "gdm")
    assert not build(configuration, runner).apply_appearance.execute(appearance).failures
    assert "color-scheme='prefer-dark'" in (root / "etc/dconf/db/gdm.d/90-chameleon").read_text()


SHELL_THEME = "usr/share/gnome-shell/gnome-shell-theme.gresource"
READ_THEME = """
import sys
from gi.repository import Gio
resource = Gio.Resource.load(sys.argv[1])
print(resource.lookup_data("/org/gnome/shell/theme/" + sys.argv[2], Gio.ResourceLookupFlags.NONE).get_data().decode())
"""


def compile_shell_theme(root: Path, dark_css: str) -> None:
    source = root / "theme-source"
    (source / "icons").mkdir(parents=True, exist_ok=True)
    (source / "gnome-shell-dark.css").write_text(dark_css)
    (source / "gnome-shell-light.css").write_text("#lockDialogGroup { background-color: #222226; }\n")
    (source / "icons" / "lock.svg").write_text("<svg/>")
    (source / "theme.xml").write_text(
        '<?xml version="1.0"?><gresources><gresource prefix="/org/gnome/shell/theme">'
        "<file>gnome-shell-dark.css</file><file>gnome-shell-light.css</file><file>icons/lock.svg</file></gresource></gresources>"
    )
    (root / SHELL_THEME).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["glib-compile-resources", f"--sourcedir={source}", f"--target={root / SHELL_THEME}", str(source / "theme.xml")], check=True)


def shell_theme_file(root: Path, name: str) -> str:
    return subprocess.run(["/usr/bin/python3", "-c", READ_THEME, str(root / SHELL_THEME), name], capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(subprocess.run(["/usr/bin/python3", "-c", "from gi.repository import Gio"], capture_output=True).returncode != 0, reason="needs PyGObject")
def test_gdm_theme_is_rebuilt_with_the_scheme_and_follows_gnome_shell_updates(tmp_path: Path) -> None:
    root = tmp_path / "root"
    compile_shell_theme(root, "#lockDialogGroup { background-color: #222226; }\n")
    base = ["--manager", "gdm", "--accent", "#3584e4", "--accent-foreground", "#ffffff", "--gnome-accent", "blue", "--color-scheme", "dark"]
    colors = ["--gdm-colors", "#10202a,#162c38,#22394a,#2b4557,#e6f2f5,#a7b2b6"]
    for _attempt in range(2):
        done = helper(root, "apply", *base, *colors)
        assert done.returncode == 0, done.stderr
    dark = shell_theme_file(root, "gnome-shell-dark.css")
    assert dark.startswith("#lockDialogGroup { background-color: #222226; }")
    assert dark.count("/* >>> chameleon login >>> */") == 1
    assert "#lockDialogGroup { background-color: #10202a; }" in dark and "rgba(230, 242, 245," in dark and "st-lighten(" in dark
    # Only GDM's login dialog: a session's lock screen draws over the blurred wallpaper and keeps GNOME's colors.
    login_rules = dark.split("/* >>> chameleon login >>> */", 1)[1]
    assert "unlock" not in login_rules
    assert all(rule.startswith((".login-dialog", "#lockDialogGroup", "#panel.login-screen")) for rule in login_rules.strip().splitlines())
    assert "/* >>> chameleon login >>> */" in shell_theme_file(root, "gnome-shell-light.css")
    assert shell_theme_file(root, "icons/lock.svg").strip() == "<svg/>"
    assert (root / (SHELL_THEME + ".chameleon-original")).is_file()
    # A GNOME Shell update puts its own theme back: that one becomes the original and gets the colors again.
    compile_shell_theme(root, "#lockDialogGroup { background-color: #111111; }\n")
    assert helper(root, "apply", *base, *colors).returncode == 0
    updated = shell_theme_file(root, "gnome-shell-dark.css")
    assert updated.startswith("#lockDialogGroup { background-color: #111111; }") and updated.count("chameleon login") == 1
