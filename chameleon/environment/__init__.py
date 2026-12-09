from ..configuration import Configuration
from ..models import Desktop, DisplayManager
from .app_processes import AppProcesses
from .extension_installer import ExtensionInstaller
from .package_installer import PackageInstaller
from .command_runner import CommandRunner
from .desktop_detector import DesktopDetector
from .display_manager_detector import DisplayManagerDetector
from .gsettings import GSettings
from .ini_editor import IniEditor
from .login_screen_helper import LoginScreenHelper
from .managed_block import ManagedBlock
from .open_windows import OpenWindows, WindowManager
from .subprocess_command_runner import SubprocessCommandRunner
from .extension_settings import ExtensionSettings
from .xcursor_reader import XcursorReader


class Environment:
    def __init__(self, configuration: Configuration, command_runner: CommandRunner | None = None) -> None:
        self.configuration = configuration
        self.command_runner: CommandRunner = command_runner or SubprocessCommandRunner()
        self.desktop: Desktop = DesktopDetector(configuration.session_variables).detect()
        self.gsettings = GSettings(self.command_runner)
        self.ini_editor = IniEditor()
        self.managed_block = ManagedBlock(configuration.managed_marker)
        self.xcursor_reader = XcursorReader()
        data_directories = [configuration.data_home, *configuration.data_dirs]
        self.tiling_settings = ExtensionSettings(self.command_runner, data_directories, "tiling-my-gnome@augvic", "org.gnome.shell.extensions.tiling-my-gnome")
        self.user_theme_settings = ExtensionSettings(
            self.command_runner, data_directories, "user-theme@gnome-shell-extensions.gcampax.github.com", "org.gnome.shell.extensions.user-theme"
        )
        self.blur_settings = ExtensionSettings(self.command_runner, data_directories, "blur-my-shell@aunetx", "org.gnome.shell.extensions.blur-my-shell")
        self.app_processes = AppProcesses(self.command_runner)
        self.open_windows = OpenWindows(self.desktop, self.command_runner, self.gsettings, configuration.data_home, configuration.cache_home)
        self.package_installer = PackageInstaller(self.command_runner, configuration.system_root)
        self.extension_installer = ExtensionInstaller(self.command_runner, self.gsettings, configuration.cache_home / "chameleon" / "downloads")
        self.display_manager: DisplayManager = DisplayManagerDetector(configuration.system_root).detect()
        self.login_screen_helper = LoginScreenHelper(self.command_runner, configuration.system_root)


__all__ = [
    "AppProcesses",
    "ExtensionInstaller",
    "PackageInstaller",
    "CommandRunner",
    "DesktopDetector",
    "DisplayManagerDetector",
    "ExtensionSettings",
    "Environment",
    "GSettings",
    "IniEditor",
    "LoginScreenHelper",
    "ManagedBlock",
    "OpenWindows",
    "SubprocessCommandRunner",
    "WindowManager",
    "XcursorReader",
]
