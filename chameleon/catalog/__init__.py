from ..configuration import Configuration
from ..environment import Environment
from ..palette import ColorMath, CustomSchemeBuilder
from ..serialization.custom_scheme_codec import CustomSchemeCodec
from .add_ons import AddOns
from .cursor_themes import CursorThemes
from .color_schemes import ColorSchemes
from .custom_schemes import CustomSchemes
from .desktop_entries import DesktopEntries
from .font_families import FontFamilies
from .gtk_themes import GtkThemes
from .icon_families import IconFamilies
from .icon_lookup import IconLookup
from .icon_themes import IconThemes
from .kde_color_schemes import KdeColorSchemes
from .kvantum_themes import KvantumThemes
from .portal_backends import PortalBackends
from .qt_platform_themes import QtPlatformThemes
from .qt_styles import QtStyles
from .theme_directories import ThemeDirectories
from .wallpapers import Wallpapers


class Catalog:
    def __init__(
        self,
        configuration: Configuration,
        environment: Environment,
        custom_scheme_codec: CustomSchemeCodec,
        color_math: ColorMath,
        custom_scheme_builder: CustomSchemeBuilder,
    ) -> None:
        self.theme_directories = ThemeDirectories(configuration)
        self.gtk_themes = GtkThemes(self.theme_directories)
        self.icon_themes = IconThemes(self.theme_directories)
        self.icon_lookup = IconLookup(self.icon_themes)
        self.icon_families = IconFamilies(self.icon_themes, self.theme_directories)
        self.cursor_themes = CursorThemes(self.icon_themes, environment.xcursor_reader)
        self.qt_styles = QtStyles()
        self.kvantum_themes = KvantumThemes(configuration)
        self.qt_platform_themes = QtPlatformThemes(environment.command_runner)
        self.kde_color_schemes = KdeColorSchemes(configuration)
        self.font_families = FontFamilies()
        self.portal_backends = PortalBackends(configuration)
        self.custom_schemes = CustomSchemes(configuration, custom_scheme_codec)
        self.add_ons = AddOns(environment, self.gtk_themes, self.kvantum_themes, self.qt_platform_themes, self.qt_styles)
        self.color_schemes = ColorSchemes(self.kde_color_schemes, self.kvantum_themes, self.custom_schemes, color_math, custom_scheme_builder)
        self.wallpapers = Wallpapers(configuration)
        self.desktop_entries = DesktopEntries(configuration)


__all__ = [
    "AddOns",
    "Catalog",
    "ColorSchemes",
    "CursorThemes",
    "CustomSchemes",
    "DesktopEntries",
    "FontFamilies",
    "GtkThemes",
    "IconFamilies",
    "IconLookup",
    "IconThemes",
    "KdeColorSchemes",
    "KvantumThemes",
    "PortalBackends",
    "QtPlatformThemes",
    "QtStyles",
    "ThemeDirectories",
    "Wallpapers",
]
