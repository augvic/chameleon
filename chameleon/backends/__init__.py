from ..catalog import Catalog
from ..configuration import Configuration
from ..environment import Environment
from ..formatting import FontFormatter
from ..preferences import Preferences
from ..palette import AccentStylesheet, BorderGradient, ColorMath, CustomSchemeBuilder, QtPaletteBuilder
from .app_fonts import AppFonts
from .backend import Backend
from .blur_my_shell import BlurMyShell
from .blur_my_shell.variant_dictionary import VariantDictionary
from .cursor_fallback import CursorFallback
from .fontconfig import Fontconfig
from .gnome_settings import GnomeSettings
from .gnome_shell_theme import GnomeShellTheme
from .gtk2 import Gtk2
from .gtk_scheme_theme import GtkSchemeTheme
from .gtk3 import Gtk3
from .gtk4 import Gtk4
from .hyprland import Hyprland
from .kde_applications import KdeApplications
from .kde_plasma import KdePlasma
from .kde_scheme_writer import KdeSchemeWriter
from .kvantum import Kvantum
from .kvantum_scheme_theme import KvantumSchemeTheme
from .login_screen import LoginScreen
from .qt_ct import QtCt
from .session_environment import SessionEnvironment
from .sway import Sway
from .tiling_my_gnome import TilingMyGnome
from .wallpaper import Wallpaper
from .xdg_portal import XdgPortal
from .xsettings import Xsettings


class Backends:
    """Every configuration target Chameleon knows how to write, in the order they are applied."""

    def __init__(
        self,
        configuration: Configuration,
        environment: Environment,
        catalog: Catalog,
        font_formatter: FontFormatter,
        color_math: ColorMath,
        palette_builder: QtPaletteBuilder,
        custom_scheme_builder: CustomSchemeBuilder,
        preferences: Preferences,
    ) -> None:
        scheme_writer = KdeSchemeWriter(configuration, catalog.kde_color_schemes, environment.ini_editor, color_math)
        accent_stylesheet = AccentStylesheet(color_math)
        self.login_screen = LoginScreen(
            configuration,
            environment.display_manager,
            environment.login_screen_helper,
            preferences,
            catalog.icon_themes,
            color_math,
            scheme_writer.composer,
            custom_scheme_builder,
            font_formatter,
            environment.command_runner,
        )
        self.tiling_my_gnome = TilingMyGnome(environment.tiling_settings, BorderGradient())
        self.app_fonts = AppFonts(configuration, environment.managed_block, font_formatter)
        self.all: list[Backend] = [
            # Before anything names it: the theme must exist when open apps switch to it.
            GtkSchemeTheme(configuration, catalog.gtk_themes, custom_scheme_builder, accent_stylesheet),
            GnomeSettings(environment.gsettings, font_formatter, color_math),
            GnomeShellTheme(configuration, environment.user_theme_settings, environment.gsettings, color_math),
            Gtk2(configuration, catalog.gtk_themes, font_formatter),
            Gtk3(configuration, environment.ini_editor, environment.managed_block, font_formatter, accent_stylesheet, custom_scheme_builder),
            Gtk4(
                configuration, catalog.gtk_themes, environment.ini_editor, environment.managed_block, font_formatter, accent_stylesheet,
                custom_scheme_builder, environment.command_runner,
            ),
            self.qt_ct(5, configuration, environment, font_formatter, palette_builder),
            self.qt_ct(6, configuration, environment, font_formatter, palette_builder),
            KdePlasma(configuration, environment.desktop, environment.command_runner, font_formatter, color_math, environment.ini_editor, scheme_writer),
            # Before Kvantum, which names it.
            KvantumSchemeTheme(configuration, catalog.kvantum_themes, custom_scheme_builder, color_math),
            Kvantum(configuration, environment.ini_editor),
            KdeApplications(
                configuration, environment.desktop, environment.ini_editor, font_formatter, scheme_writer, environment.command_runner, environment.open_windows,
            ),
            Hyprland(configuration, environment.desktop, environment.command_runner, environment.managed_block, BorderGradient()),
            Sway(configuration, environment.desktop, environment.command_runner),
            Xsettings(configuration, environment.desktop, environment.command_runner, font_formatter),
            CursorFallback(configuration, environment.ini_editor),
            SessionEnvironment(configuration, environment.desktop, environment.command_runner),
            Fontconfig(configuration, environment.command_runner, font_formatter),
            XdgPortal(configuration, environment.desktop, environment.command_runner, catalog.portal_backends),
            self.app_fonts,
            Wallpaper(configuration, environment.desktop, environment.command_runner, environment.gsettings, environment.managed_block),
            self.tiling_my_gnome,
            BlurMyShell(environment.blur_settings, VariantDictionary(), color_math, configuration.application_data / "application-blur.json"),
            self.login_screen,
        ]

    def qt_ct(self, version: int, configuration: Configuration, environment: Environment, font_formatter: FontFormatter, palette_builder: QtPaletteBuilder) -> QtCt:
        return QtCt(version, configuration, environment.desktop, environment.command_runner, environment.ini_editor, font_formatter, palette_builder)

    def available(self) -> list[Backend]:
        return [backend for backend in self.all if backend.is_available()]

    def find(self, key: str) -> Backend | None:
        return next((backend for backend in self.all if backend.key == key), None)


__all__ = [
    "AppFonts",
    "Backend",
    "Backends",
    "BlurMyShell",
    "CursorFallback",
    "Fontconfig",
    "GnomeSettings",
    "GnomeShellTheme",
    "Gtk2",
    "GtkSchemeTheme",
    "Gtk3",
    "Gtk4",
    "Hyprland",
    "KdeApplications",
    "KdePlasma",
    "KdeSchemeWriter",
    "LoginScreen",
    "Kvantum",
    "KvantumSchemeTheme",
    "QtCt",
    "SessionEnvironment",
    "Sway",
    "TilingMyGnome",
    "Wallpaper",
    "XdgPortal",
    "Xsettings",
]
