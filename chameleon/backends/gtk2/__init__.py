from pathlib import Path

from ...catalog import GtkThemes
from ...configuration import Configuration
from ...formatting import FontFormatter
from ...models import Appearance, ToolkitChoices


class Gtk2:
    key = "gtk2"
    label = "GTK 2"
    description = "~/.gtkrc-2.0, read by legacy GTK 2 applications."

    def __init__(self, configuration: Configuration, gtk_themes: GtkThemes, font_formatter: FontFormatter) -> None:
        self.path = configuration.home / ".gtkrc-2.0"
        self.gtk_themes = gtk_themes
        self.font_formatter = font_formatter

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.path]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        values: dict[str, str] = {
            "gtk-font-name": f'"{self.font_formatter.gtk(appearance.fonts.interface)}"',
            "gtk-cursor-theme-size": str(appearance.cursors.size),
            "gtk-xft-antialias": "0" if appearance.fonts.antialiasing == "none" else "1",
            "gtk-xft-hinting": "0" if appearance.fonts.hinting == "none" else "1",
            "gtk-xft-hintstyle": f'"{self.font_formatter.hint_style(appearance.fonts.hinting)}"',
            "gtk-xft-rgba": f'"{self.font_formatter.xft_rgba(appearance.fonts.antialiasing)}"',
        }
        entry = self.gtk_themes.find(toolkits.gtk_theme)
        if entry is not None and entry.supports("gtk-2.0"):
            values["gtk-theme-name"] = f'"{entry.name}"'
        if appearance.icons.theme:
            values["gtk-icon-theme-name"] = f'"{appearance.icons.theme}"'
        if appearance.cursors.theme:
            values["gtk-cursor-theme-name"] = f'"{appearance.cursors.theme}"'
        self.write(values)

    def write(self, values: dict[str, str]) -> None:
        lines = self.path.read_text(encoding="utf-8", errors="replace").splitlines() if self.path.is_file() else []
        output: list[str] = []
        for line in lines:
            key = line.split("=", 1)[0].strip()
            if key in values:
                output.append(f"{key}={values.pop(key)}")
            else:
                output.append(line)
        output += [f"{key}={value}" for key, value in values.items()]
        self.path.write_text("\n".join(output) + "\n", encoding="utf-8")
