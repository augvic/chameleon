from ..backends import Backends
from ..catalog import Catalog
from ..configuration import Configuration
from ..environment import Environment
from ..formatting import FontFormatter
from ..palette import ColorMath, CustomSchemeBuilder, SvgRecolorer
from ..preferences import Preferences
from ..serialization import AppearanceCodec, CustomSchemeCodec
from ..synchronization import Synchronization
from .apply_appearance import ApplyAppearance
from .apply_appearance.folder_theme_builder import FolderThemeBuilder
from .capture_appearance import CaptureAppearance
from .create_backup import CreateBackup
from .delete_backup import DeleteBackup
from .delete_custom_scheme import DeleteCustomScheme
from .delete_profile import DeleteProfile
from .export_profile import ExportProfile
from .import_profile import ImportProfile
from .launch_gtk_preview import LaunchGtkPreview
from .list_backups import ListBackups
from .list_profiles import ListProfiles
from .load_profile import LoadProfile
from .restore_backup import RestoreBackup
from .allow_unattended_login_screen import AllowUnattendedLoginScreen
from .install_add_ons import InstallAddOns
from .integrate_desktop import IntegrateDesktop
from .reopen_apps import ReopenApps
from .register_switch_shortcut import RegisterSwitchShortcut
from .save_custom_scheme import SaveCustomScheme
from .save_profile import SaveProfile
from .store_wallpaper import StoreWallpaper
from .update_login_screen import UpdateLoginScreen


class Actions:
    def __init__(
        self,
        configuration: Configuration,
        environment: Environment,
        catalog: Catalog,
        backends: Backends,
        synchronization: Synchronization,
        codec: AppearanceCodec,
        font_formatter: FontFormatter,
        color_math: ColorMath,
        svg_recolorer: SvgRecolorer,
        custom_scheme_codec: CustomSchemeCodec,
        custom_scheme_builder: CustomSchemeBuilder,
        preferences: Preferences,
    ) -> None:
        self.build_backup_actions(configuration, backends)
        self.build_profile_actions(configuration, codec)
        self.capture_appearance = CaptureAppearance(configuration, environment, catalog.icon_themes, catalog.icon_families, font_formatter, color_math)
        self.apply_appearance = ApplyAppearance(
            backends.all,
            synchronization,
            FolderThemeBuilder(configuration, catalog.icon_themes, svg_recolorer, environment.command_runner),
            self.create_backup,
            self.list_backups,
        )
        self.launch_gtk_preview = LaunchGtkPreview(environment.command_runner)
        self.save_custom_scheme = SaveCustomScheme(configuration, catalog.custom_schemes, custom_scheme_codec, custom_scheme_builder, color_math)
        self.delete_custom_scheme = DeleteCustomScheme(configuration, catalog.custom_schemes)
        self.store_wallpaper = StoreWallpaper(configuration, catalog.wallpapers)
        self.register_switch_shortcut = RegisterSwitchShortcut(configuration, environment, preferences)
        self.update_login_screen = UpdateLoginScreen(backends.login_screen, synchronization)
        self.allow_unattended_login_screen = AllowUnattendedLoginScreen(environment.login_screen_helper, preferences)
        self.integrate_desktop = IntegrateDesktop(
            configuration, environment.command_runner, self.register_switch_shortcut, environment.desktop, environment.open_windows.gnome
        )
        self.install_add_ons = InstallAddOns(environment.package_installer, environment.extension_installer)
        self.reopen_apps = ReopenApps(configuration, environment.open_windows, catalog.desktop_entries, environment.app_processes)

    def build_backup_actions(self, configuration: Configuration, backends: Backends) -> None:
        self.create_backup = CreateBackup(configuration, backends.all)
        self.list_backups = ListBackups(configuration)
        self.restore_backup = RestoreBackup(configuration, backends.all)
        self.delete_backup = DeleteBackup(configuration)

    def build_profile_actions(self, configuration: Configuration, codec: AppearanceCodec) -> None:
        self.save_profile = SaveProfile(configuration, codec)
        self.list_profiles = ListProfiles(configuration)
        self.load_profile = LoadProfile(codec)
        self.delete_profile = DeleteProfile()
        self.export_profile = ExportProfile(codec)
        self.import_profile = ImportProfile(codec, self.save_profile)


__all__ = [
    "Actions",
    "AllowUnattendedLoginScreen",
    "ApplyAppearance",
    "CaptureAppearance",
    "IntegrateDesktop",
    "InstallAddOns",
    "ReopenApps",
    "CreateBackup",
    "DeleteBackup",
    "DeleteCustomScheme",
    "DeleteProfile",
    "ExportProfile",
    "ImportProfile",
    "LaunchGtkPreview",
    "ListBackups",
    "ListProfiles",
    "LoadProfile",
    "RegisterSwitchShortcut",
    "RestoreBackup",
    "SaveCustomScheme",
    "SaveProfile",
    "StoreWallpaper",
    "UpdateLoginScreen",
]
