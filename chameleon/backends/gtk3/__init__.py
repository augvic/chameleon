from pathlib import Path

from ...configuration import Configuration
from ...environment import IniEditor, ManagedBlock
from ...formatting import FontFormatter
from ...models import Appearance, ToolkitChoices
from ...palette import AccentStylesheet, CustomSchemeBuilder


SCHEME_MARKER = "chameleon-scheme:"


class Gtk3:
    key = "gtk3"
    label = "GTK 3"
    description = "~/.config/gtk-3.0/settings.ini plus the accent color (also used for selections) in gtk.css."

    def __init__(
        self,
        configuration: Configuration,
        ini_editor: IniEditor,
        managed_block: ManagedBlock,
        font_formatter: FontFormatter,
        accent_stylesheet: AccentStylesheet,
        custom_scheme_builder: CustomSchemeBuilder,
    ) -> None:
        self.directory = configuration.config_home / "gtk-3.0"
        self.ini_editor = ini_editor
        self.managed_block = managed_block
        self.font_formatter = font_formatter
        self.accent_stylesheet = accent_stylesheet
        self.custom_scheme_builder = custom_scheme_builder

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.directory / "settings.ini", self.directory / "gtk.css"]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.ini_editor.update(self.directory / "settings.ini", "Settings", self.settings(appearance, toolkits))
        self.managed_block.write(self.directory / "gtk.css", self.css(appearance, toolkits), "/*", " */")

    def settings(self, appearance: Appearance, toolkits: ToolkitChoices) -> dict[str, str | None]:
        fonts = appearance.fonts
        return {
            "gtk-theme-name": toolkits.gtk_scheme_theme or toolkits.gtk_theme,
            "gtk-icon-theme-name": appearance.icons.theme or None,
            "gtk-cursor-theme-name": appearance.cursors.theme or None,
            "gtk-cursor-theme-size": str(appearance.cursors.size),
            "gtk-font-name": self.font_formatter.gtk(fonts.interface),
            "gtk-application-prefer-dark-theme": "1" if toolkits.gtk_dark else "0",
            "gtk-xft-antialias": "0" if fonts.antialiasing == "none" else "1",
            "gtk-xft-hinting": "0" if fonts.hinting == "none" else "1",
            "gtk-xft-hintstyle": self.font_formatter.hint_style(fonts.hinting),
            "gtk-xft-rgba": self.font_formatter.xft_rgba(fonts.antialiasing),
        }

    def css(self, appearance: Appearance, toolkits: ToolkitChoices) -> str:
        # The marker lets Chameleon read back which scheme it applied, which GNOME's own settings cannot tell.
        marker = [f"/* {SCHEME_MARKER} {toolkits.color_scheme} */"] if toolkits.color_scheme else []
        if toolkits.gtk_scheme_theme:
            # The generated theme carries the scheme and the accent. gtk.css is read once and outranks any theme, so
            # colors repeated here would pin open apps to the previous scheme when the theme changes.
            return "\n".join(marker)
        custom = self.custom_scheme_builder.gtk3_rules(toolkits.gtk_custom) if toolkits.gtk_custom is not None else []
        return "\n".join([*marker, *custom, self.accent_css(appearance)])

    def accent_css(self, appearance: Appearance) -> str:
        return "\n".join(self.accent_stylesheet.gtk3_rules(appearance.colors.accent))
