from pathlib import Path

from ...models import Desktop
from ..command_runner import CommandRunner
from ..gsettings import GSettings
from .gnome_windows import GnomeWindows
from .window_manager import WindowManager


class OpenWindows:
    """GNOME's open windows, through Chameleon's own GNOME Shell extension."""

    def __init__(self, desktop: Desktop, command_runner: CommandRunner, gsettings: GSettings, data_home: Path) -> None:
        self.gnome = GnomeWindows(command_runner, gsettings, data_home)
        self.manager: WindowManager | None = self.gnome if desktop.is_any("gnome") else None

    def available(self) -> WindowManager | None:
        return self.manager if self.manager is not None and self.manager.is_available() else None


__all__ = ["GnomeWindows", "OpenWindows", "WindowManager"]
