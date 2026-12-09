import shutil
from pathlib import Path

from ...catalog import GtkThemes
from ...configuration import Configuration
from ...models import Appearance, ToolkitChoices
from ...palette import AccentStylesheet, CustomSchemeBuilder

PREFIX = "Chameleon-GTK-"


class GtkSchemeTheme:
    """Writes the GTK theme that dresses GTK 3 and plain GTK 4 apps in the color scheme: adw-gtk3, light or dark,
    with the scheme's named colors and the accent laid over it. GTK's own Adwaita paints with fixed colors, so only a
    theme like adw-gtk3 can wear a scheme; and as a theme, not gtk.css, it reaches apps that are already open,
    because they restyle whenever the theme name changes. Nothing is written when adw-gtk3 is not installed."""

    key = "gtk_scheme_theme"
    label = "GTK scheme theme (adw-gtk3)"
    description = "A GTK theme in the color scheme's colors, built on adw-gtk3 when it is installed, so open GTK apps restyle too."

    def __init__(self, configuration: Configuration, gtk_themes: GtkThemes, custom_scheme_builder: CustomSchemeBuilder, accent_stylesheet: AccentStylesheet) -> None:
        self.themes = configuration.data_home / "themes"
        self.gtk_themes = gtk_themes
        self.custom_scheme_builder = custom_scheme_builder
        self.accent_stylesheet = accent_stylesheet

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        base = self.gtk_themes.find(toolkits.gtk_scheme_base) if toolkits.gtk_scheme_base else None
        if not toolkits.gtk_scheme_theme or base is None or toolkits.palette is None:
            return
        target = self.themes / toolkits.gtk_scheme_theme
        files = {
            "index.theme": f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={toolkits.gtk_scheme_theme}\nComment={base.name} in the colors of {toolkits.palette.name}, by Chameleon\n",
            "gtk-3.0/gtk.css": self.stylesheet(base.path / "gtk-3.0" / "gtk.css", self.custom_scheme_builder.gtk3_rules(toolkits.palette), self.accent_stylesheet.gtk3_rules(appearance.colors.accent)),
            "gtk-4.0/gtk.css": self.stylesheet(base.path / "gtk-4.0" / "gtk.css", self.custom_scheme_builder.gtk4_rules(toolkits.palette), self.accent_stylesheet.gtk4_rules(appearance.colors.accent)),
        }
        for name, text in files.items():
            path = target / name
            if not path.is_file() or path.read_text(encoding="utf-8", errors="replace") != text:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        self.remove_old_themes(keep=target.name)

    def stylesheet(self, base: Path, scheme_rules: list[str], accent_rules: list[str]) -> str:
        imported = [f'@import url("file://{base}");'] if base.is_file() else []
        return "\n".join([*imported, *scheme_rules, *accent_rules]) + "\n"

    def remove_old_themes(self, keep: str) -> None:
        """Open apps already moved to the new name; only that one is still in use."""
        if not self.themes.is_dir():
            return
        for folder in self.themes.iterdir():
            if folder.name.startswith(PREFIX) and folder.name != keep:
                shutil.rmtree(folder, ignore_errors=True)
