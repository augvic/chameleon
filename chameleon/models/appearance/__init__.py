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
    gtk_color_scheme: str = "light"
    qt_color_scheme: str = "BreezeLight"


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
class Appearance:
    name: str = "Untitled"
    themes: ThemeSettings = field(default_factory=ThemeSettings)
    colors: ColorSettings = field(default_factory=ColorSettings)
    icons: IconSettings = field(default_factory=IconSettings)
    cursors: CursorSettings = field(default_factory=CursorSettings)
    fonts: FontSettings = field(default_factory=FontSettings)
    portals: PortalSettings = field(default_factory=PortalSettings)
    wallpaper: WallpaperSettings = field(default_factory=WallpaperSettings)
