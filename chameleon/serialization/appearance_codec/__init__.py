import dataclasses
import json

from ...errors import ProfileFormatError
from ...models import (
    AppFont,
    Appearance,
    ColorSettings,
    CursorSettings,
    FontSettings,
    FontSpec,
    IconSettings,
    PortalSettings,
    ThemeSettings,
    WallpaperSettings,
    WindowBorderSettings,
)
from ...palette import BorderGradient, ColorMath

FORMAT_NAME = "chameleon-profile"
FORMAT_VERSION = 1
Mapping = dict[str, object]


class AppearanceCodec:
    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math
        self.border_gradient = BorderGradient()

    def dumps(self, appearance: Appearance) -> str:
        document = {"format": FORMAT_NAME, "version": FORMAT_VERSION, "appearance": dataclasses.asdict(appearance)}
        return json.dumps(document, indent=2, ensure_ascii=False) + "\n"

    def loads(self, text: str) -> Appearance:
        try:
            document = json.loads(text)
        except json.JSONDecodeError as error:
            raise ProfileFormatError(f"The profile is not valid JSON (line {error.lineno}).") from error
        root = self.mapping(document, "profile")
        if root.get("format") != FORMAT_NAME:
            raise ProfileFormatError("This file is not a Chameleon profile.")
        version = root.get("version")
        if not isinstance(version, int) or version > FORMAT_VERSION:
            raise ProfileFormatError("This profile was made by a newer version of Chameleon.")
        return self.appearance(self.mapping(root.get("appearance"), "appearance"))

    def appearance(self, data: Mapping) -> Appearance:
        defaults = Appearance()
        return Appearance(
            name=self.text(data, "name", defaults.name),
            themes=self.themes(self.section(data, "themes")),
            colors=self.colors(self.section(data, "colors")),
            icons=self.icons(self.section(data, "icons")),
            cursors=self.cursors(self.section(data, "cursors")),
            fonts=self.fonts(self.section(data, "fonts")),
            portals=self.portals(self.section(data, "portals")),
            wallpaper=self.wallpaper(self.section(data, "wallpaper")),
            window_borders=self.window_borders(self.section(data, "window_borders")),
        )

    def window_borders(self, data: Mapping) -> WindowBorderSettings:
        return WindowBorderSettings(focused=self.border_colors(data, "focused"), unfocused=self.border_colors(data, "unfocused"))

    def border_colors(self, data: Mapping, key: str) -> list[str]:
        raw = data.get(key, [])
        if not isinstance(raw, list) or len(raw) > 10:
            raise ProfileFormatError(f"window_borders.{key} must be a list of up to 10 colors.")
        if not all(isinstance(color, str) and self.border_gradient.is_valid(color) for color in raw):
            raise ProfileFormatError(f"window_borders.{key} has a color that is not valid.")
        return [self.border_gradient.normalize(color) for color in raw]

    def themes(self, data: Mapping) -> ThemeSettings:
        scheme = self.text(data, "color_scheme", "")
        # The very first profiles used this key for GNOME's own setting.
        if scheme and scheme not in ("prefer-dark", "prefer-light", "default"):
            if not scheme.strip():
                raise ProfileFormatError("'color_scheme' must name a color scheme.")
            return ThemeSettings(color_scheme=scheme)
        return ThemeSettings(color_scheme=self.legacy_scheme(data))

    def legacy_scheme(self, data: Mapping) -> str:
        """Profiles from before schemes were unified chose GTK and Qt apart. The most specific choice wins: a custom
        GTK scheme, then a Qt scheme other than Breeze's plain light and dark, then GNOME's light or dark."""
        legacy = "dark" if self.text(data, "color_scheme", "") == "prefer-dark" else ""
        gtk = self.text(data, "gtk_color_scheme", "")
        if gtk.startswith("custom:") and len(gtk) > len("custom:"):
            return gtk
        qt = self.text(data, "qt_color_scheme", "") or self.text(data, "kde_color_scheme", "")
        if qt.startswith("Custom-"):
            return "custom:" + qt.removeprefix("Custom-")
        if qt and qt not in ("BreezeLight", "BreezeDark", "light", "dark"):
            return qt
        dark = legacy == "dark" or gtk == "dark" or (not gtk and qt in ("BreezeDark", "dark"))
        return "adwaita:dark" if dark else "adwaita:light"

    def wallpaper(self, data: Mapping) -> WallpaperSettings:
        return WallpaperSettings(
            desktop=self.text(data, "desktop", ""),
            lock_screen=self.text(data, "lock_screen", ""),
            login_screen=self.text(data, "login_screen", ""),
            fit=self.choice(data, "fit", ("zoom", "scaled", "stretched", "centered", "wallpaper", "spanned"), "zoom"),
        )

    def colors(self, data: Mapping) -> ColorSettings:
        defaults = ColorSettings()
        return ColorSettings(accent=self.color(data, "accent", defaults.accent))

    def icons(self, data: Mapping) -> IconSettings:
        return IconSettings(theme=self.text(data, "theme", ""))

    def cursors(self, data: Mapping) -> CursorSettings:
        return CursorSettings(theme=self.text(data, "theme", ""), size=int(self.number(data, "size", 24)))

    def fonts(self, data: Mapping) -> FontSettings:
        defaults = FontSettings()
        app_fonts_raw = data.get("app_fonts", [])
        if not isinstance(app_fonts_raw, list):
            raise ProfileFormatError("fonts.app_fonts must be a list.")
        app_fonts = [self.app_font(self.mapping(item, "fonts.app_fonts[]")) for item in app_fonts_raw]
        return FontSettings(
            interface=self.font(data, "interface", defaults.interface),
            document=self.font(data, "document", defaults.document),
            monospace=self.font(data, "monospace", defaults.monospace),
            window_title=self.font(data, "window_title", defaults.window_title),
            scaling=self.number(data, "scaling", defaults.scaling),
            antialiasing=self.choice(data, "antialiasing", ("none", "grayscale", "rgba"), defaults.antialiasing),
            hinting=self.choice(data, "hinting", ("none", "slight", "medium", "full"), defaults.hinting),
            app_fonts=app_fonts,
        )

    def app_font(self, data: Mapping) -> AppFont:
        return AppFont(application=self.text(data, "application", ""), font=self.font(data, "font", FontSpec("Monospace", 11)))

    def portals(self, data: Mapping) -> PortalSettings:
        raw = data.get("interfaces", {})
        interfaces = self.mapping(raw, "portals.interfaces")
        return PortalSettings(
            default=self.text(data, "default", ""),
            interfaces={key: value for key, value in interfaces.items() if isinstance(value, str)},
        )

    def font(self, data: Mapping, key: str, default: FontSpec) -> FontSpec:
        if key not in data:
            return FontSpec(default.family, default.size)
        raw = self.mapping(data[key], key)
        size = self.number(raw, "size", default.size)
        if not 1 <= size <= 200:
            raise ProfileFormatError(f"Font size for '{key}' is out of range.")
        return FontSpec(self.text(raw, "family", default.family), size)

    def mapping(self, value: object, label: str) -> Mapping:
        if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
            raise ProfileFormatError(f"'{label}' must be an object.")
        return value

    def section(self, data: Mapping, key: str) -> Mapping:
        return self.mapping(data.get(key, {}), key)

    def text(self, data: Mapping, key: str, default: str) -> str:
        value = data.get(key, default)
        if not isinstance(value, str):
            raise ProfileFormatError(f"'{key}' must be text.")
        return value

    def number(self, data: Mapping, key: str, default: float) -> float:
        value = data.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ProfileFormatError(f"'{key}' must be a number.")
        return float(value)

    def boolean(self, data: Mapping, key: str, default: bool) -> bool:
        value = data.get(key, default)
        if not isinstance(value, bool):
            raise ProfileFormatError(f"'{key}' must be true or false.")
        return value

    def choice(self, data: Mapping, key: str, options: tuple[str, ...], default: str) -> str:
        value = self.text(data, key, default)
        if value not in options:
            raise ProfileFormatError(f"'{key}' must be one of: {', '.join(options)}.")
        return value

    def color(self, data: Mapping, key: str, default: str) -> str:
        value = self.text(data, key, default)
        if not self.color_math.is_valid(value):
            raise ProfileFormatError(f"'{key}' is not a valid color.")
        return self.color_math.normalize(value)
