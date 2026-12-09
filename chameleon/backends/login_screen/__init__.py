import hashlib
import re
from pathlib import Path

from ...catalog import IconThemes
from ...configuration import Configuration
from ...environment import CommandRunner, LoginScreenHelper
from ...errors import SafeError
from ...formatting import FontFormatter
from ...models import Appearance, CustomScheme, DisplayManager, ToolkitChoices
from ...palette import ColorMath, CustomSchemeBuilder
from ...preferences import Preferences
from ..kde_scheme_writer.color_scheme_composer import ColorSchemeComposer
from .system_font import SystemFont
from .system_icon_theme import SystemIconTheme

LOGIN_SCHEME = "ChameleonLogin"
PLAIN_SECTION = re.compile(r"^[A-Za-z:]+(\]\[[A-Za-z]+)?$")
PLAIN_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9-]*$")
PLAIN_VALUE = re.compile(r"^[A-Za-z0-9 ,.#_+-]*$")
GREETERS: dict[str, str] = {"lightdm-gtk-greeter": "lightdm-gtk", "lightdm-slick-greeter": "lightdm-slick", "regreet": "regreet"}
# GTK 3 greeters read GTK 3's named colors; ReGreet is a GTK 4 program.
GTK3_GREETERS = ("lightdm-gtk", "lightdm-slick")


class LoginScreen:
    """Gives the login screen the user's appearance, as far as its display manager allows.

    The files belong to root, so chameleon-login-screen writes them: with the administrator password, or without it
    once the user allowed that. It only runs when something the login screen shows actually changed."""

    key = "login_screen"
    label = "Login screen"
    description = "The display manager's color scheme, background, cursor, accent color, interface font and icons, written with administrator rights."

    def __init__(
        self,
        configuration: Configuration,
        display_manager: DisplayManager,
        helper: LoginScreenHelper,
        preferences: Preferences,
        icon_themes: IconThemes,
        color_math: ColorMath,
        scheme_composer: ColorSchemeComposer,
        custom_scheme_builder: CustomSchemeBuilder,
        font_formatter: FontFormatter,
        command_runner: CommandRunner,
    ) -> None:
        self.display_manager = display_manager
        self.helper = helper
        self.preferences = preferences
        self.color_math = color_math
        self.scheme_composer = scheme_composer
        self.custom_scheme_builder = custom_scheme_builder
        self.icon_themes = icon_themes
        self.system_icon_theme = SystemIconTheme(configuration, icon_themes)
        self.system_font = SystemFont(configuration, command_runner)
        self.font_formatter = font_formatter
        self.system_root = configuration.system_root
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
        self.update(appearance, toolkits)

    def update(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        arguments, colors = self.request(appearance, toolkits)
        fingerprint = self.fingerprint(arguments, colors)
        if self.is_current(fingerprint):
            return
        self.helper.apply(arguments, colors, self.preferences.login_screen_unattended())
        self.state_file.write_text(fingerprint, encoding="utf-8")

    def has_changes(self, appearance: Appearance, toolkits: ToolkitChoices) -> bool:
        """Whether applying the appearance would change what the login screen shows."""
        if not self.is_available():
            return False
        arguments, colors = self.request(appearance, toolkits)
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

    def request(self, appearance: Appearance, toolkits: ToolkitChoices) -> tuple[list[str], str]:
        """The helper's arguments, and the text it reads from its input (the scheme's colors)."""
        accent = self.color_math.normalize(appearance.colors.accent)
        arguments = [
            "--manager", self.manager(),
            "--accent", accent,
            "--accent-foreground", self.color_math.readable_foreground(accent),
            "--gnome-accent", self.color_math.nearest_gnome_accent(accent),
            "--color-scheme", "dark" if toolkits.gtk_dark else "light",
        ]
        image = appearance.wallpaper.login_screen or appearance.wallpaper.desktop
        if self.display_manager.supports_background and image:
            if not Path(image).is_file():
                raise SafeError(f"The login screen image {Path(image).name} no longer exists.")
            arguments += ["--image", image]
        if appearance.cursors.theme:
            arguments += ["--cursor-theme", appearance.cursors.theme, "--cursor-size", str(appearance.cursors.size)]
        # The generated theme only changes folder icons. Using the base also keeps the request identical when the
        # switcher calls us before those folders are generated for the desktop.
        icons = toolkits.gtk_icon_theme or appearance.icons.theme
        if icons:
            icons = self.icon_themes.generated_base(icons) or icons
            arguments += ["--icon-theme", icons]
        for folder in self.system_icon_theme.folders_to_copy(icons, appearance.cursors.theme):
            arguments += ["--copy-icon-theme", str(folder)]

        font = appearance.fonts.interface
        if font.family:
            if self.display_manager.key == "sddm":
                # Qt 6 reads the Qt 5 representation too, so this also works with older SDDM greeters.
                arguments += ["--sddm-font", self.font_formatter.qt5(font)]
            else:
                arguments += ["--font-name", self.font_formatter.gtk(font)]
            for source in self.system_font.files_to_copy(font.family):
                arguments += ["--copy-font", str(source)]

        if self.manager() == "gdm" and toolkits.palette is not None:
            arguments += ["--gdm-colors", ",".join(self.gdm_colors(toolkits.palette))]
        colors = ""
        if self.display_manager.key == "sddm":
            theme = self.display_manager.greeter
            if theme and (self.system_root / "usr/share/sddm/themes" / theme).is_dir():
                arguments += ["--sddm-theme", theme]
            arguments.append("--sddm-colors")
            colors = self.sddm_colors(accent, toolkits.kde_color_scheme)
        elif self.manager() in (*GTK3_GREETERS, "regreet") and toolkits.gtk_custom is not None:
            arguments.append("--gtk-colors")
            builder = self.custom_scheme_builder
            rules = builder.gtk3_rules(toolkits.gtk_custom) if self.manager() in GTK3_GREETERS else builder.gtk4_rules(toolkits.gtk_custom)
            colors = "\n".join(rules)
        return arguments, colors

    def gdm_colors(self, palette: CustomScheme) -> list[str]:
        """Background, surface, field, hovered field, text and secondary text, for GDM's rebuilt theme. Fields and
        buttons need to stand apart from the background even when a scheme's surface is its background."""
        math = self.color_math
        background, text = palette.background, palette.text
        surface = palette.surface if abs(math.luminance(palette.surface) - math.luminance(background)) > 0.02 else math.mix(background, text, 0.08)
        return [background, surface, math.mix(surface, text, 0.08), math.mix(surface, text, 0.14), text, math.mix(text, background, 0.3)]

    def sddm_colors(self, accent: str, scheme: str) -> str:
        """SDDM's Breeze theme takes its colors from the sddm user's KDE settings, as Plasma's own "Apply Plasma
        Settings" button writes them there: the profile's scheme, with the accent."""
        sections = self.scheme_composer.compose(scheme, accent)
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
        for index, option in enumerate(arguments):
            if option == "--image":
                digest.update(Path(arguments[index + 1]).read_bytes())
            if option == "--copy-font":
                info = Path(arguments[index + 1]).stat()
                digest.update(f"{info.st_size}:{info.st_mtime_ns}\0".encode())
        return digest.hexdigest()

    def is_current(self, fingerprint: str) -> bool:
        return self.state_file.is_file() and self.state_file.read_text(encoding="utf-8").strip() == fingerprint
