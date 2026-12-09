import re
from urllib.parse import unquote

from ...catalog import IconFamilies, IconThemes
from ...catalog.kde_color_schemes import GENERATED_PREFIX
from ...configuration import Configuration
from ...environment import Environment
from ...formatting import FontFormatter
from ...models import Appearance, FontSpec
from ...palette import BorderGradient, ColorMath
from ...palette.color_math import GNOME_ACCENTS

INTERFACE = "org.gnome.desktop.interface"
ACCENT_RULE = re.compile(r"@define-color accent_color (#[0-9a-fA-F]{6});")
SCHEME_RULE = re.compile(r"chameleon-scheme: (\S.*?) \*/")
WM = "org.gnome.desktop.wm.preferences"


class CaptureAppearance:
    """Reads what the system currently uses, so editing starts from reality instead of defaults."""

    def __init__(
        self,
        configuration: Configuration,
        environment: Environment,
        icon_themes: IconThemes,
        icon_families: IconFamilies,
        font_formatter: FontFormatter,
        color_math: ColorMath,
    ) -> None:
        self.configuration = configuration
        self.environment = environment
        self.icon_themes = icon_themes
        self.icon_families = icon_families
        self.font_formatter = font_formatter
        self.color_math = color_math
        self.border_gradient = BorderGradient()

    def execute(self) -> Appearance:
        appearance = Appearance(name="Current system")
        self.capture_gtk(appearance)
        self.capture_gsettings(appearance)
        self.capture_qt(appearance)
        self.capture_icons(appearance)
        self.capture_portals(appearance)
        self.capture_exact_accent(appearance)
        self.capture_wallpaper(appearance)
        self.capture_window_borders(appearance)
        return appearance

    def capture_window_borders(self, appearance: Appearance) -> None:
        tiling_settings = self.environment.tiling_settings
        if not tiling_settings.is_available():
            return
        focused = self.border_gradient.parse(tiling_settings.get_string("active-border") or "")
        unfocused = self.border_gradient.parse(tiling_settings.get_string("inactive-border") or "")
        appearance.window_borders.focused = focused.colors if focused is not None else []
        appearance.window_borders.unfocused = unfocused.colors if unfocused is not None else []

    def capture_wallpaper(self, appearance: Appearance) -> None:
        gsettings = self.environment.gsettings
        desktop = self.file_path(gsettings.get_string("org.gnome.desktop.background", "picture-uri") or "")
        lock_screen = self.file_path(gsettings.get_string("org.gnome.desktop.screensaver", "picture-uri") or "")
        appearance.wallpaper.desktop = desktop
        appearance.wallpaper.lock_screen = "" if lock_screen == desktop else lock_screen
        option = gsettings.get_string("org.gnome.desktop.background", "picture-options") or ""
        if option in ("zoom", "scaled", "stretched", "centered", "wallpaper", "spanned"):
            appearance.wallpaper.fit = option

    def file_path(self, uri: str) -> str:
        return unquote(uri.removeprefix("file://")) if uri.startswith("file://") else ""

    def capture_exact_accent(self, appearance: Appearance) -> None:
        """GNOME only stores a named accent, so the exact color Chameleon applied is read back from its GTK block."""
        stylesheet = self.configuration.config_home / "gtk-3.0" / "gtk.css"
        if not stylesheet.is_file():
            return
        css = stylesheet.read_text(encoding="utf-8", errors="replace")
        match = ACCENT_RULE.search(css)
        if match is not None:
            appearance.colors.accent = match.group(1).lower()
        scheme = SCHEME_RULE.search(css)
        if scheme is not None:
            # The exact scheme Chameleon applied, which nothing else records.
            appearance.themes.color_scheme = scheme.group(1)

    def capture_gtk(self, appearance: Appearance) -> None:
        settings = self.environment.ini_editor.read(self.configuration.config_home / "gtk-3.0" / "settings.ini").get("Settings", {})
        if "dark" in settings.get("gtk-theme-name", "").lower():
            appearance.themes.color_scheme = "adwaita:dark"
        appearance.icons.theme = settings.get("gtk-icon-theme-name", "")
        appearance.cursors.theme = settings.get("gtk-cursor-theme-name", "")
        if settings.get("gtk-cursor-theme-size", "").isdigit():
            appearance.cursors.size = int(settings["gtk-cursor-theme-size"])
        if "gtk-font-name" in settings:
            appearance.fonts.interface = self.font_formatter.parse_gtk(settings["gtk-font-name"], appearance.fonts.interface)
        if settings.get("gtk-application-prefer-dark-theme") in ("1", "true"):
            appearance.themes.color_scheme = "adwaita:dark"

    def capture_gsettings(self, appearance: Appearance) -> None:
        gsettings = self.environment.gsettings
        if not gsettings.is_available():
            return
        appearance.icons.theme = gsettings.get_string(INTERFACE, "icon-theme") or appearance.icons.theme
        appearance.cursors.theme = gsettings.get_string(INTERFACE, "cursor-theme") or appearance.cursors.theme
        size = gsettings.get(INTERFACE, "cursor-size")
        if size and size.split()[-1].isdigit():
            appearance.cursors.size = int(size.split()[-1])
        color_scheme = gsettings.get_string(INTERFACE, "color-scheme")
        if color_scheme:
            appearance.themes.color_scheme = "adwaita:dark" if color_scheme == "prefer-dark" else "adwaita:light"
        accent = gsettings.get_string(INTERFACE, "accent-color")
        if accent in GNOME_ACCENTS:
            appearance.colors.accent = GNOME_ACCENTS[accent]
        self.capture_gsettings_fonts(appearance)

    def capture_gsettings_fonts(self, appearance: Appearance) -> None:
        gsettings = self.environment.gsettings
        fonts = appearance.fonts
        fonts.interface = self.font(INTERFACE, "font-name", fonts.interface)
        fonts.document = self.font(INTERFACE, "document-font-name", fonts.document)
        fonts.monospace = self.font(INTERFACE, "monospace-font-name", fonts.monospace)
        fonts.window_title = self.font(WM, "titlebar-font", fonts.window_title)
        scaling = gsettings.get(INTERFACE, "text-scaling-factor")
        try:
            fonts.scaling = float(scaling) if scaling else fonts.scaling
        except ValueError:
            pass
        antialiasing = gsettings.get_string(INTERFACE, "font-antialiasing")
        if antialiasing in ("none", "grayscale", "rgba"):
            fonts.antialiasing = antialiasing
        hinting = gsettings.get_string(INTERFACE, "font-hinting")
        if hinting in ("none", "slight", "medium", "full"):
            fonts.hinting = hinting

    def font(self, schema: str, key: str, fallback: FontSpec) -> FontSpec:
        raw = self.environment.gsettings.get_string(schema, key)
        return self.font_formatter.parse_gtk(raw, fallback) if raw else fallback

    def capture_qt(self, appearance: Appearance) -> None:
        kdeglobals = self.environment.ini_editor.read(self.configuration.config_home / "kdeglobals")
        scheme = self.generated_scheme_base(kdeglobals.get("General", {}).get("ColorScheme", ""))
        # Breeze's plain light and dark are what GNOME's own schemes give Qt, so GNOME's setting already says it.
        if scheme.startswith("Custom-"):
            appearance.themes.color_scheme = "custom:" + scheme.removeprefix("Custom-")
        elif scheme and scheme not in ("BreezeLight", "BreezeDark"):
            appearance.themes.color_scheme = scheme
        if self.environment.desktop.is_any("kde"):
            self.capture_kde(appearance)

    def generated_scheme_base(self, scheme: str) -> str:
        if not scheme.startswith(GENERATED_PREFIX):
            return scheme
        generated = self.configuration.data_home / "color-schemes" / f"{scheme}.colors"
        return self.environment.ini_editor.read(generated).get("General", {}).get("X-Chameleon-Base", "")

    def capture_kde(self, appearance: Appearance) -> None:
        kdeglobals = self.environment.ini_editor.read(self.configuration.config_home / "kdeglobals")
        appearance.icons.theme = kdeglobals.get("Icons", {}).get("Theme", appearance.icons.theme)
        accent = kdeglobals.get("General", {}).get("AccentColor", "")
        channels = accent.split(",")
        if len(channels) >= 3 and all(channel.strip().isdigit() for channel in channels[:3]):
            appearance.colors.accent = self.color_math.from_rgb(tuple(float(channel) for channel in channels[:3]))  # type: ignore[arg-type]

    def capture_icons(self, appearance: Appearance) -> None:
        """The system holds a variant, maybe with recolored folders; the profile keeps the family it belongs to."""
        if appearance.icons.theme:
            variant = self.icon_themes.generated_base(appearance.icons.theme) or appearance.icons.theme
            appearance.icons.theme = self.icon_families.family_name(variant)

    def capture_portals(self, appearance: Appearance) -> None:
        preferred = self.environment.ini_editor.read(self.configuration.config_home / "xdg-desktop-portal" / "portals.conf").get("preferred", {})
        appearance.portals.default = preferred.pop("default", "")
        appearance.portals.interfaces = {key: value for key, value in preferred.items() if key.startswith("org.freedesktop.impl.portal.")}
