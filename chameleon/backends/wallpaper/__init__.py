from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner, GSettings, ManagedBlock
from ...models import Appearance, Desktop, ToolkitChoices
from .gnome_wallpaper import GnomeWallpaper
from .hyprland_wallpaper import HyprlandWallpaper
from .plasma_wallpaper import PlasmaWallpaper
from .sway_wallpaper import SwayWallpaper
from .xfce_wallpaper import XfceWallpaper


class Wallpaper:
    key = "wallpaper"
    label = "Wallpaper and lock screen"
    description = "Desktop and lock screen backgrounds for GNOME, Cinnamon, MATE, KDE Plasma, Hyprland, Sway and Xfce."

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner, gsettings: GSettings, managed_block: ManagedBlock) -> None:
        self.gnome = GnomeWallpaper(gsettings)
        self.plasma = PlasmaWallpaper(configuration, desktop, command_runner)
        self.hyprland = HyprlandWallpaper(configuration, desktop, command_runner, managed_block)
        self.sway = SwayWallpaper(configuration, desktop, command_runner, managed_block)
        self.xfce = XfceWallpaper(command_runner)

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [*self.plasma.managed_files(), *self.hyprland.managed_files(), *self.sway.managed_files()]

    def snapshot_settings(self) -> dict[str, str]:
        return self.gnome.snapshot()

    def restore_settings(self, values: dict[str, str]) -> None:
        self.gnome.restore(values)

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        wallpaper = appearance.wallpaper
        if not wallpaper.desktop:
            return
        desktop = Path(wallpaper.desktop)
        lock_screen = Path(wallpaper.lock_screen or wallpaper.desktop)
        self.gnome.apply(desktop, lock_screen, wallpaper.fit)
        self.plasma.apply(desktop, lock_screen, wallpaper.fit)
        self.hyprland.apply(desktop, lock_screen, wallpaper.fit)
        self.sway.apply(desktop, lock_screen, wallpaper.fit)
        self.xfce.apply(desktop, wallpaper.fit)


__all__ = ["GnomeWallpaper", "HyprlandWallpaper", "PlasmaWallpaper", "SwayWallpaper", "Wallpaper", "XfceWallpaper"]
