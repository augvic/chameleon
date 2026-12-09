from pathlib import Path

from ...catalog import GtkThemes
from ...configuration import Configuration
from ...environment import CommandRunner, IniEditor, ManagedBlock
from ...formatting import FontFormatter
from ...models import Appearance, ToolkitChoices
from ...palette import AccentStylesheet, CustomSchemeBuilder
from .background_apps import BackgroundApps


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
        accent_stylesheet: AccentStylesheet,
        custom_scheme_builder: CustomSchemeBuilder,
        command_runner: CommandRunner,
    ) -> None:
        self.directory = configuration.config_home / "gtk-4.0"
        self.background_apps = BackgroundApps(command_runner)
        self.gtk_themes = gtk_themes
        self.ini_editor = ini_editor
        self.managed_block = managed_block
        self.font_formatter = font_formatter
        self.accent_stylesheet = accent_stylesheet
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
        stylesheet_file = self.directory / "gtk.css"
        before = stylesheet_file.read_text(encoding="utf-8", errors="replace") if stylesheet_file.is_file() else ""
        for stylesheet in ("gtk.css", "gtk-dark.css"):
            self.write_stylesheet(stylesheet, theme_folder, appearance, toolkits)
        if stylesheet_file.read_text(encoding="utf-8", errors="replace") != before:
            self.background_apps.restart_when_closed()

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
        lines += self.scheme_rules(appearance, toolkits)
        self.managed_block.write(self.directory / stylesheet, "\n".join(lines), "/*", " */", at_top=True)

    def scheme_rules(self, appearance: Appearance, toolkits: ToolkitChoices) -> list[str]:
        """libadwaita apps take the scheme from here, read once when they start. Open apps follow the light or dark
        style live, so the colors hold only while the style is the scheme's own: switching to a scheme of the other
        tone turns open apps to GNOME's own light or dark at once, and apps opened afterwards get the exact colors.
        Only the CSS variables libadwaita reads are written, as named colors cannot change with the style."""
        rules = self.custom_scheme_builder.gtk4_rules(toolkits.gtk_custom) if toolkits.gtk_custom is not None else []
        variables = [rule for rule in [*rules, *self.accent_rules(appearance)] if rule.startswith(":root")]
        style = "dark" if toolkits.gtk_dark else "light"
        return [f"@media (prefers-color-scheme: {style}) {{", *(f"  {rule}" for rule in variables), "}"]

    def accent_rules(self, appearance: Appearance) -> list[str]:
        return self.accent_stylesheet.gtk4_rules(appearance.colors.accent)
