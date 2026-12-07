import hashlib
import re
from pathlib import Path

from ...catalog import IconThemes
from ...configuration import Configuration
from ...environment import LoginScreenHelper
from ...errors import SafeError
from ...models import Appearance, DisplayManager, ToolkitChoices
from ...palette import ColorMath
from ...preferences import Preferences
from ..kde_scheme_writer.color_scheme_composer import ColorSchemeComposer
from .system_cursor_theme import SystemCursorTheme

LOGIN_SCHEME = "ChameleonLogin"
# KDE's own default colors, so SDDM's Breeze theme only changes its accent.
SDDM_BASE_SCHEME = "BreezeLight"
PLAIN_SECTION = re.compile(r"^[A-Za-z:]+(\]\[[A-Za-z]+)?$")
PLAIN_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9-]*$")
PLAIN_VALUE = re.compile(r"^[A-Za-z0-9 ,.#_+-]*$")
GREETERS: dict[str, str] = {"lightdm-gtk-greeter": "lightdm-gtk", "lightdm-slick-greeter": "lightdm-slick", "regreet": "regreet"}


class LoginScreen:
    """Gives the login screen the user's background, cursor and accent color, as far as its display manager allows.

    The files belong to root, so chameleon-login-screen writes them: with the administrator password, or without it
    once the user allowed that. It only runs when something the login screen shows actually changed."""

    key = "login_screen"
    label = "Login screen"
    description = "The display manager's background, cursor and accent color (GDM, SDDM, LightDM or greetd with ReGreet), written with administrator rights."

    def __init__(
        self,
        configuration: Configuration,
        display_manager: DisplayManager,
        helper: LoginScreenHelper,
        preferences: Preferences,
        icon_themes: IconThemes,
        color_math: ColorMath,
        scheme_composer: ColorSchemeComposer,
    ) -> None:
        self.display_manager = display_manager
        self.helper = helper
        self.preferences = preferences
        self.color_math = color_math
        self.scheme_composer = scheme_composer
        self.cursor_theme = SystemCursorTheme(configuration, icon_themes)
        self.state_file = configuration.application_data / "login-screen.sha256"

    def is_available(self) -> bool:
        return self.manager() != ""

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.update(appearance)

    def update(self, appearance: Appearance) -> None:
        arguments, colors = self.request(appearance)
        fingerprint = self.fingerprint(arguments, colors)
        if self.is_current(fingerprint):
            return
        self.helper.apply(arguments, colors, self.preferences.login_screen_unattended())
        self.state_file.write_text(fingerprint, encoding="utf-8")

    def has_changes(self, appearance: Appearance) -> bool:
        """Whether applying the appearance would change what the login screen shows."""
        if not self.is_available():
            return False
        arguments, colors = self.request(appearance)
        return not self.is_current(self.fingerprint(arguments, colors))

    def needs_password(self) -> bool:
        return not (self.preferences.login_screen_unattended() and self.helper.is_installed())

    def manager(self) -> str:
        """The login screen as chameleon-login-screen names it, or "" when it cannot change it."""
        manager = self.display_manager
        if not manager.supports_appearance:
            return ""
        if manager.key in ("gdm", "sddm"):
            return manager.key
        return GREETERS.get(manager.greeter, "")

    def request(self, appearance: Appearance) -> tuple[list[str], str]:
        """The helper's arguments, and the text it reads from its input (SDDM's colors)."""
        accent = self.color_math.normalize(appearance.colors.accent)
        arguments = [
            "--manager", self.manager(),
            "--accent", accent,
            "--accent-foreground", self.color_math.readable_foreground(accent),
            "--gnome-accent", self.color_math.nearest_gnome_accent(accent),
        ]
        image = appearance.wallpaper.login_screen or appearance.wallpaper.desktop
        if self.display_manager.supports_background and image:
            if not Path(image).is_file():
                raise SafeError(f"The login screen image {Path(image).name} no longer exists.")
            arguments += ["--image", image]
            if self.display_manager.key == "sddm":
                arguments += ["--sddm-theme", self.display_manager.greeter]
        if appearance.cursors.theme:
            arguments += ["--cursor-theme", appearance.cursors.theme, "--cursor-size", str(appearance.cursors.size)]
            for folder in self.cursor_theme.folders_to_copy(appearance.cursors.theme):
                arguments += ["--copy-cursor-theme", str(folder)]
        colors = ""
        if self.display_manager.key == "sddm":
            arguments.append("--sddm-colors")
            colors = self.sddm_colors(accent)
        return arguments, colors

    def sddm_colors(self, accent: str) -> str:
        """SDDM's Breeze theme takes its colors from the sddm user's KDE settings, as Plasma's own "Apply Plasma
        Settings" button writes them there."""
        sections = self.scheme_composer.compose(SDDM_BASE_SCHEME, accent)
        sections["General"].update({"Name": LOGIN_SCHEME, "ColorScheme": LOGIN_SCHEME})
        # Only plain keys and values: chameleon-login-screen refuses anything else, translated names included.
        plain = {
            section: {key: value for key, value in values.items() if PLAIN_KEY.match(key) and PLAIN_VALUE.match(value)}
            for section, values in sections.items()
            if PLAIN_SECTION.match(section)
        }
        return self.scheme_composer.render(plain)

    def fingerprint(self, arguments: list[str], colors: str) -> str:
        digest = hashlib.sha256("\0".join([*arguments, colors, self.helper.version(self.helper.script())]).encode())
        if "--image" in arguments:
            digest.update(Path(arguments[arguments.index("--image") + 1]).read_bytes())
        return digest.hexdigest()

    def is_current(self, fingerprint: str) -> bool:
        return self.state_file.is_file() and self.state_file.read_text(encoding="utf-8").strip() == fingerprint
