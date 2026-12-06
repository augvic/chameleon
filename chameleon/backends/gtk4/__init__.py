from pathlib import Path

from ...catalog import GtkThemes
from ...configuration import Configuration
from ...environment import IniEditor, ManagedBlock
from ...formatting import FontFormatter
from ...models import Appearance, ToolkitChoices
from ...palette import ColorMath, CustomSchemeBuilder


class Gtk4:
    key = "gtk4"
    label = "GTK 4 / libadwaita"
    description = "~/.config/gtk-4.0: settings.ini, theme stylesheet import and libadwaita accent colors."

    def __init__(
        self,
        configuration: Configuration,
        gtk_themes: GtkThemes,
        ini_editor: IniEditor,
        managed_block: ManagedBlock,
        font_formatter: FontFormatter,
        color_math: ColorMath,
        custom_scheme_builder: CustomSchemeBuilder,
    ) -> None:
        self.directory = configuration.config_home / "gtk-4.0"
        self.gtk_themes = gtk_themes
        self.ini_editor = ini_editor
        self.managed_block = managed_block
        self.font_formatter = font_formatter
        self.color_math = color_math
        self.custom_scheme_builder = custom_scheme_builder

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.directory / "settings.ini", self.directory / "gtk.css", self.directory / "gtk-dark.css"]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.ini_editor.update(self.directory / "settings.ini", "Settings", self.settings(appearance, toolkits))
        theme_folder = self.theme_folder(toolkits.gtk_theme)
        for stylesheet in ("gtk.css", "gtk-dark.css"):
            self.write_stylesheet(stylesheet, theme_folder, appearance, toolkits)

    def settings(self, appearance: Appearance, toolkits: ToolkitChoices) -> dict[str, str | None]:
        fonts = appearance.fonts
        return {
            "gtk-theme-name": toolkits.gtk_theme if self.supports_gtk4(toolkits.gtk_theme) else None,
            "gtk-icon-theme-name": appearance.icons.theme or None,
            "gtk-cursor-theme-name": appearance.cursors.theme or None,
            "gtk-cursor-theme-size": str(appearance.cursors.size),
            "gtk-font-name": self.font_formatter.gtk(fonts.interface),
            "gtk-application-prefer-dark-theme": "1" if toolkits.gtk_dark else "0",
            "gtk-hint-font-metrics": "1" if fonts.hinting != "none" else "0",
        }

    def supports_gtk4(self, theme: str) -> bool:
        entry = self.gtk_themes.find(theme) if theme else None
        return entry is not None and entry.supports("gtk-4.0")

    def theme_folder(self, theme: str) -> Path | None:
        entry = self.gtk_themes.find(theme) if theme else None
        if entry is None or not entry.supports("gtk-4.0"):
            return None
        return entry.path / "gtk-4.0"

    def write_stylesheet(self, stylesheet: str, theme_folder: Path | None, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        lines: list[str] = []
        if theme_folder is not None:
            source = theme_folder / stylesheet
            if not source.is_file():
                source = theme_folder / "gtk.css"
            if source.is_file():
                lines.append(f'@import url("file://{source}");')
        if toolkits.gtk_custom is not None:
            lines += self.custom_scheme_builder.gtk4_rules(toolkits.gtk_custom)
        lines += self.accent_rules(appearance)
        self.managed_block.write(self.directory / stylesheet, "\n".join(lines), "/*", " */", at_top=True)

    def accent_rules(self, appearance: Appearance) -> list[str]:
        accent = self.color_math.normalize(appearance.colors.accent)
        foreground = self.color_math.readable_foreground(accent)
        return [
            f"@define-color accent_color {accent};",
            f"@define-color accent_bg_color {accent};",
            f"@define-color accent_fg_color {foreground};",
            f"@define-color theme_selected_bg_color {accent};",
            f":root {{ --accent-color: {accent}; --accent-bg-color: {accent}; --accent-fg-color: {foreground}; }}",
        ]
