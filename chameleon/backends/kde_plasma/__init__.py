from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner, IniEditor
from ...errors import CommandFailedError
from ...formatting import FontFormatter
from ...models import Appearance, Desktop, ToolkitChoices
from ...palette import ColorMath
from ..kde_scheme_writer import KdeSchemeWriter

CHANGE_ICONS_HELPERS = ("/usr/lib/plasma-changeicons", "/usr/libexec/plasma-changeicons", "/usr/lib/x86_64-linux-gnu/libexec/plasma-changeicons")


class KdePlasma:
    key = "kde_plasma"
    label = "KDE Plasma"
    description = "The whole Plasma desktop through its own tools: color scheme with accent, Plasma style, widget style, icons, cursor and fonts."

    def __init__(
        self,
        configuration: Configuration,
        desktop: Desktop,
        command_runner: CommandRunner,
        font_formatter: FontFormatter,
        color_math: ColorMath,
        ini_editor: IniEditor,
        scheme_writer: KdeSchemeWriter,
    ) -> None:
        self.configuration = configuration
        self.ini_editor = ini_editor
        self.scheme_writer = scheme_writer
        self.desktop = desktop
        self.command_runner = command_runner
        self.font_formatter = font_formatter
        self.color_math = color_math

    def is_available(self) -> bool:
        return self.desktop.is_any("kde") and self.command_runner.exists("kwriteconfig6")

    def managed_files(self) -> list[Path]:
        files = [self.configuration.config_home / name for name in ("kdeglobals", "kcminputrc", "kcmfonts", "kwinrc", "plasmarc")]
        return [*files, *self.scheme_writer.active_files(files[0])]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        self.command_runner.run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.apply_color_scheme(appearance, toolkits)
        self.apply_style_and_icons(appearance, toolkits)
        self.apply_cursor(appearance)
        self.apply_fonts(appearance)
        self.command_runner.run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])

    def write(self, file: str, group: str, key: str, value: str) -> None:
        result = self.command_runner.run(["kwriteconfig6", "--file", file, "--group", group, "--key", key, value])
        if not result.succeeded:
            raise CommandFailedError(f"kwriteconfig6 failed for {file}/{group}/{key}: {result.stderr.strip()}")

    def apply_color_scheme(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        name, _sections = self.scheme_writer.write(toolkits.kde_color_scheme, appearance.colors.accent)
        result = self.command_runner.run(["plasma-apply-colorscheme", name])
        output = f"{result.stdout} {result.stderr}".strip()
        if not result.succeeded and "already" not in output:
            raise CommandFailedError(f"Plasma could not apply the color scheme: {output}")
        self.write("kdeglobals", "General", "AccentColor", self.color_math.to_kde(appearance.colors.accent))
        self.follow_color_scheme_in_plasma_style()

    def follow_color_scheme_in_plasma_style(self) -> None:
        """Panels and widgets only change with the color scheme under the default Breeze Plasma style; its fixed
        dark and light variants would keep the old look."""
        plasma_style = self.ini_editor.read(self.configuration.config_home / "plasmarc").get("Theme", {}).get("name", "default")
        if plasma_style in ("breeze-dark", "breeze-light"):
            self.command_runner.run(["plasma-apply-desktoptheme", "default"])

    def apply_style_and_icons(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.write("kdeglobals", "KDE", "widgetStyle", toolkits.qt_style)
        icon_theme = toolkits.qt_icon_theme or appearance.icons.theme
        if not icon_theme:
            return
        self.write("kdeglobals", "Icons", "Theme", icon_theme)
        (self.configuration.cache_home / "icon-cache.kcache").unlink(missing_ok=True)
        helper = next((path for path in CHANGE_ICONS_HELPERS if Path(path).exists()), None)
        if helper:
            self.command_runner.run([helper, icon_theme])

    def apply_cursor(self, appearance: Appearance) -> None:
        if not appearance.cursors.theme:
            return
        result = self.command_runner.run(["plasma-apply-cursortheme", "--size", str(appearance.cursors.size), appearance.cursors.theme])
        if not result.succeeded:
            self.write("kcminputrc", "Mouse", "cursorTheme", appearance.cursors.theme)
            self.write("kcminputrc", "Mouse", "cursorSize", str(appearance.cursors.size))

    def apply_fonts(self, appearance: Appearance) -> None:
        fonts = appearance.fonts
        interface = self.font_formatter.qt6(fonts.interface)
        for key in ("font", "menuFont", "toolBarFont"):
            self.write("kdeglobals", "General", key, interface)
        self.write("kdeglobals", "General", "fixed", self.font_formatter.qt6(fonts.monospace))
        self.write("kdeglobals", "WM", "activeFont", self.font_formatter.qt6(fonts.window_title))
        self.write("kdeglobals", "General", "XftAntialias", "false" if fonts.antialiasing == "none" else "true")
        self.write("kdeglobals", "General", "XftHintStyle", self.font_formatter.hint_style(fonts.hinting))
        self.write("kdeglobals", "General", "XftSubPixel", self.font_formatter.xft_rgba(fonts.antialiasing))
        dpi = round(96 * fonts.scaling)
        self.write("kcmfonts", "General", "forceFontDPI", "0" if dpi == 96 else str(dpi))
