from pathlib import Path

from ...environment import GSettings
from ...formatting import FontFormatter
from ...models import Appearance, ToolkitChoices
from ...palette import ColorMath

INTERFACE = "org.gnome.desktop.interface"
WM = "org.gnome.desktop.wm.preferences"
SNAPSHOT_KEYS: tuple[tuple[str, str], ...] = (
    (INTERFACE, "gtk-theme"),
    (INTERFACE, "icon-theme"),
    (INTERFACE, "cursor-theme"),
    (INTERFACE, "cursor-size"),
    (INTERFACE, "font-name"),
    (INTERFACE, "document-font-name"),
    (INTERFACE, "monospace-font-name"),
    (INTERFACE, "text-scaling-factor"),
    (INTERFACE, "color-scheme"),
    (INTERFACE, "accent-color"),
    (INTERFACE, "font-antialiasing"),
    (INTERFACE, "font-hinting"),
    (INTERFACE, "font-rgba-order"),
    (WM, "titlebar-font"),
)


class GnomeSettings:
    key = "gnome_settings"
    label = "GSettings (GNOME, libadwaita, portals)"
    description = "org.gnome.desktop.interface keys, read by GNOME, libadwaita apps and the GTK settings portal."

    def __init__(self, gsettings: GSettings, font_formatter: FontFormatter, color_math: ColorMath) -> None:
        self.gsettings = gsettings
        self.font_formatter = font_formatter
        self.color_math = color_math

    def is_available(self) -> bool:
        return self.gsettings.is_available() and self.gsettings.has_key(INTERFACE, "gtk-theme")

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        snapshot: dict[str, str] = {}
        for schema, key in SNAPSHOT_KEYS:
            value = self.gsettings.get(schema, key)
            if value is not None:
                snapshot[f"{schema}/{key}"] = value
        return snapshot

    def restore_settings(self, values: dict[str, str]) -> None:
        for compound, value in values.items():
            schema, _, key = compound.rpartition("/")
            self.gsettings.set_raw(schema, key, value)

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.apply_themes(appearance, toolkits)
        self.apply_fonts(appearance)
        # "default" keeps GNOME Shell dark; only "prefer-light" (GNOME 47+) makes the shell itself light.
        if not self.gsettings.set_string(INTERFACE, "color-scheme", toolkits.desktop_color_scheme):
            self.gsettings.set_string(INTERFACE, "color-scheme", "default")
        self.gsettings.set_string(INTERFACE, "accent-color", self.color_math.nearest_gnome_accent(appearance.colors.accent))

    def apply_themes(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.gsettings.set_string(INTERFACE, "gtk-theme", toolkits.live_gtk_theme)
        if appearance.icons.theme:
            self.gsettings.set_string(INTERFACE, "icon-theme", appearance.icons.theme)
        if appearance.cursors.theme:
            self.gsettings.set_string(INTERFACE, "cursor-theme", appearance.cursors.theme)
        self.gsettings.set_number(INTERFACE, "cursor-size", appearance.cursors.size)

    def apply_fonts(self, appearance: Appearance) -> None:
        fonts = appearance.fonts
        self.gsettings.set_string(INTERFACE, "font-name", self.font_formatter.gtk(fonts.interface))
        self.gsettings.set_string(INTERFACE, "document-font-name", self.font_formatter.gtk(fonts.document))
        self.gsettings.set_string(INTERFACE, "monospace-font-name", self.font_formatter.gtk(fonts.monospace))
        self.gsettings.set_string(WM, "titlebar-font", self.font_formatter.gtk(fonts.window_title))
        self.gsettings.set_number(INTERFACE, "text-scaling-factor", round(fonts.scaling, 2))
        self.gsettings.set_string(INTERFACE, "font-antialiasing", fonts.antialiasing)
        self.gsettings.set_string(INTERFACE, "font-hinting", fonts.hinting)
        self.gsettings.set_string(INTERFACE, "font-rgba-order", "rgb")
