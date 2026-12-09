from dataclasses import dataclass, field


@dataclass
class FontSpec:
    family: str
    size: float


@dataclass
class AppFont:
    application: str
    font: FontSpec


@dataclass
class ThemeSettings:
    """One color scheme for the whole desktop: "adwaita:light" or "adwaita:dark", an installed KDE scheme's name
    (Kvantum's included) or "custom:<slug>" for one the user designed."""

    color_scheme: str = "adwaita:light"


@dataclass
class ColorSettings:
    accent: str = "#3584e4"


@dataclass
class IconSettings:
    theme: str = ""


@dataclass
class CursorSettings:
    theme: str = ""
    size: int = 24


@dataclass
class FontSettings:
    interface: FontSpec = field(default_factory=lambda: FontSpec("Cantarell", 11))
    document: FontSpec = field(default_factory=lambda: FontSpec("Cantarell", 11))
    monospace: FontSpec = field(default_factory=lambda: FontSpec("Monospace", 11))
    window_title: FontSpec = field(default_factory=lambda: FontSpec("Cantarell", 11))
    scaling: float = 1.0
    antialiasing: str = "grayscale"
    hinting: str = "slight"
    app_fonts: list[AppFont] = field(default_factory=list)


@dataclass
class PortalSettings:
    default: str = ""
    interfaces: dict[str, str] = field(default_factory=dict)


@dataclass
class WallpaperSettings:
    desktop: str = ""
    lock_screen: str = ""
    login_screen: str = ""
    fit: str = "zoom"


@dataclass
class WindowBorderSettings:
    """Border colors for the Tiling My Gnome extension. Several colors make a gradient; an empty list leaves the
    extension's own setting untouched, so profiles made before this existed change nothing."""

    focused: list[str] = field(default_factory=list)
    unfocused: list[str] = field(default_factory=list)


@dataclass
class Appearance:
    name: str = "Untitled"
    themes: ThemeSettings = field(default_factory=ThemeSettings)
    colors: ColorSettings = field(default_factory=ColorSettings)
    icons: IconSettings = field(default_factory=IconSettings)
    cursors: CursorSettings = field(default_factory=CursorSettings)
    fonts: FontSettings = field(default_factory=FontSettings)
    portals: PortalSettings = field(default_factory=PortalSettings)
    wallpaper: WallpaperSettings = field(default_factory=WallpaperSettings)
    window_borders: WindowBorderSettings = field(default_factory=WindowBorderSettings)
