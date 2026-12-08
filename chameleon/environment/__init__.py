from ..configuration import Configuration
from ..models import Desktop, DisplayManager
from .command_runner import CommandRunner
from .desktop_detector import DesktopDetector
from .display_manager_detector import DisplayManagerDetector
from .gsettings import GSettings
from .ini_editor import IniEditor
from .login_screen_helper import LoginScreenHelper
from .managed_block import ManagedBlock
from .subprocess_command_runner import SubprocessCommandRunner
from .tiling_settings import TilingSettings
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
        self.tiling_settings = TilingSettings(self.command_runner, [configuration.data_home, *configuration.data_dirs])
        self.display_manager: DisplayManager = DisplayManagerDetector(configuration.system_root).detect()
        self.login_screen_helper = LoginScreenHelper(self.command_runner, configuration.system_root)


__all__ = [
    "CommandRunner",
    "DesktopDetector",
    "DisplayManagerDetector",
    "Environment",
    "GSettings",
    "IniEditor",
    "LoginScreenHelper",
    "ManagedBlock",
    "SubprocessCommandRunner",
    "TilingSettings",
    "XcursorReader",
]
