from pathlib import Path

from ...models import Desktop
from ..command_runner import CommandRunner
from ..gsettings import GSettings
from .gnome_windows import GnomeWindows
from .hyprland_windows import HyprlandWindows
from .kwin_windows import KwinWindows
from .sway_windows import SwayWindows
from .window_manager import WindowManager


class OpenWindows:
    """The open windows of whichever desktop is running, through the one way each desktop offers."""

    def __init__(self, desktop: Desktop, command_runner: CommandRunner, gsettings: GSettings, data_home: Path, cache_home: Path) -> None:
        self.gnome = GnomeWindows(command_runner, gsettings, data_home)
        self.manager: WindowManager | None = None
        if desktop.is_any("gnome"):
            self.manager = self.gnome
        elif desktop.is_any("kde"):
            self.manager = KwinWindows(command_runner, cache_home / "chameleon" / "kwin-scripts")
        elif desktop.is_any("hyprland"):
            self.manager = HyprlandWindows(command_runner)
        elif desktop.is_any("sway"):
            self.manager = SwayWindows(command_runner)

    def available(self) -> WindowManager | None:
        return self.manager if self.manager is not None and self.manager.is_available() else None


__all__ = ["GnomeWindows", "HyprlandWindows", "KwinWindows", "OpenWindows", "SwayWindows", "WindowManager"]
