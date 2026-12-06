from ..configuration import Configuration
from ..models import Desktop
from .command_runner import CommandRunner
from .desktop_detector import DesktopDetector
from .gsettings import GSettings
from .ini_editor import IniEditor
from .managed_block import ManagedBlock
from .subprocess_command_runner import SubprocessCommandRunner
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


__all__ = [
    "CommandRunner",
    "DesktopDetector",
    "Environment",
    "GSettings",
    "IniEditor",
    "ManagedBlock",
    "SubprocessCommandRunner",
    "XcursorReader",
]
