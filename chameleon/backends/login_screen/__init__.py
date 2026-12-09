import hashlib
from pathlib import Path

from ...catalog import IconThemes
from ...configuration import Configuration
from ...environment import CommandRunner, LoginScreenHelper
from ...formatting import FontFormatter
from ...models import Appearance, CustomScheme, DisplayManager, ToolkitChoices
from ...palette import ColorMath
from ...preferences import Preferences
from .system_font import SystemFont
from .system_icon_theme import SystemIconTheme



class LoginScreen:
    """Gives GDM, GNOME's login screen, the user's appearance: color scheme, accent, cursor, icons and font.

    The files belong to root, so chameleon-login-screen writes them: with the administrator password, or without it
    once the user allowed that. It only runs when something the login screen shows actually changed."""

    key = "login_screen"
    label = "Login screen"
    description = "GDM's color scheme, cursor, accent color, interface font and icons, written with administrator rights."

    def __init__(
        self,
        configuration: Configuration,
        display_manager: DisplayManager,
        helper: LoginScreenHelper,
        preferences: Preferences,
        icon_themes: IconThemes,
        color_math: ColorMath,
        font_formatter: FontFormatter,
        command_runner: CommandRunner,
    ) -> None:
        self.display_manager = display_manager
        self.helper = helper
        self.preferences = preferences
        self.color_math = color_math
        self.icon_themes = icon_themes
        self.system_icon_theme = SystemIconTheme(configuration, icon_themes)
        self.system_font = SystemFont(configuration, command_runner)
        self.font_formatter = font_formatter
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
        arguments = self.request(appearance, toolkits)
        fingerprint = self.fingerprint(arguments)
        if self.is_current(fingerprint):
            return
        self.helper.apply(arguments, "", self.preferences.login_screen_unattended())
        self.state_file.write_text(fingerprint, encoding="utf-8")

    def has_changes(self, appearance: Appearance, toolkits: ToolkitChoices) -> bool:
        """Whether applying the appearance would change what the login screen shows."""
        if not self.is_available():
            return False
        return not self.is_current(self.fingerprint(self.request(appearance, toolkits)))

    def needs_password(self) -> bool:
        return not (self.preferences.login_screen_unattended() and self.helper.is_installed())

    def manager(self) -> str:
        """"gdm" when the login screen is GDM, the only one Chameleon dresses; "" otherwise."""
        return "gdm" if self.display_manager.key == "gdm" else ""

    def request(self, appearance: Appearance, toolkits: ToolkitChoices) -> list[str]:
        """The helper's arguments."""
        accent = self.color_math.normalize(appearance.colors.accent)
        arguments = [
            "--manager", self.manager(),
            "--accent", accent,
            "--accent-foreground", self.color_math.readable_foreground(accent),
            "--gnome-accent", self.color_math.nearest_gnome_accent(accent),
            "--color-scheme", "dark" if toolkits.gtk_dark else "light",
        ]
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
            arguments += ["--font-name", self.font_formatter.gtk(font)]
            for source in self.system_font.files_to_copy(font.family):
                arguments += ["--copy-font", str(source)]

        if toolkits.palette is not None:
            arguments += ["--gdm-colors", ",".join(self.gdm_colors(toolkits.palette))]
        return arguments

    def gdm_colors(self, palette: CustomScheme) -> list[str]:
        """Background, surface, field, hovered field, text and secondary text, for GDM's rebuilt theme. Fields and
        buttons need to stand apart from the background even when a scheme's surface is its background."""
        math = self.color_math
        background, text = palette.background, palette.text
        surface = palette.surface if abs(math.luminance(palette.surface) - math.luminance(background)) > 0.02 else math.mix(background, text, 0.08)
        return [background, surface, math.mix(surface, text, 0.08), math.mix(surface, text, 0.14), text, math.mix(text, background, 0.3)]

    def fingerprint(self, arguments: list[str]) -> str:
        digest = hashlib.sha256("\0".join([*arguments, self.helper.version(self.helper.script())]).encode())
        for index, option in enumerate(arguments):
            if option == "--copy-font":
                info = Path(arguments[index + 1]).stat()
                digest.update(f"{info.st_size}:{info.st_mtime_ns}\0".encode())
        return digest.hexdigest()

    def is_current(self, fingerprint: str) -> bool:
        return self.state_file.is_file() and self.state_file.read_text(encoding="utf-8").strip() == fingerprint
