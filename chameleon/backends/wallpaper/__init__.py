from pathlib import Path

from ...environment import GSettings
from ...models import Appearance, ToolkitChoices
from .gnome_wallpaper import GnomeWallpaper


class Wallpaper:
    key = "wallpaper"
    label = "Wallpaper and lock screen"
    description = "GNOME's desktop and lock screen backgrounds."

    def __init__(self, gsettings: GSettings) -> None:
        self.gnome = GnomeWallpaper(gsettings)

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return self.gnome.snapshot()

    def restore_settings(self, values: dict[str, str]) -> None:
        self.gnome.restore(values)

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        wallpaper = appearance.wallpaper
        if not wallpaper.desktop:
            return
        desktop = Path(wallpaper.desktop)
        self.gnome.apply(desktop, Path(wallpaper.lock_screen or wallpaper.desktop), wallpaper.fit)


__all__ = ["GnomeWallpaper", "Wallpaper"]
