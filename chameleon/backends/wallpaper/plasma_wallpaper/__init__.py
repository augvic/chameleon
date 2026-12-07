from pathlib import Path

from ....configuration import Configuration
from ....environment import CommandRunner
from ....models import Desktop

FILL_MODES: dict[str, str] = {
    "zoom": "preserveAspectCrop",
    "scaled": "preserveAspectFit",
    "stretched": "stretch",
    "centered": "pad",
    "wallpaper": "tile",
    "spanned": "preserveAspectCrop",
}
LOCK_SCREEN_GROUPS = ("Greeter", "Wallpaper", "org.kde.image", "General")


class PlasmaWallpaper:
    """Plasma sets its desktop wallpaper through plasmashell, and its lock screen reads kscreenlockerrc."""

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner) -> None:
        self.lock_configuration = configuration.config_home / "kscreenlockerrc"
        self.desktop = desktop
        self.command_runner = command_runner

    def managed_files(self) -> list[Path]:
        return [self.lock_configuration]

    def apply(self, desktop: Path, lock_screen: Path, fit: str) -> None:
        if self.desktop.is_any("kde"):
            self.command_runner.run(["plasma-apply-wallpaperimage", "--fill-mode", FILL_MODES.get(fit, "preserveAspectCrop"), str(desktop)])
        if self.command_runner.exists("kwriteconfig6"):
            groups = [argument for group in LOCK_SCREEN_GROUPS for argument in ("--group", group)]
            self.command_runner.run(["kwriteconfig6", "--file", "kscreenlockerrc", *groups, "--key", "Image", lock_screen.as_uri()])
            self.command_runner.run(["kwriteconfig6", "--file", "kscreenlockerrc", *groups, "--key", "FillMode", self.lock_fill_mode(fit)])

    def lock_fill_mode(self, fit: str) -> str:
        """kscreenlockerrc stores Qt's Image.FillMode numbers."""
        return {"stretched": "0", "scaled": "1", "zoom": "2", "wallpaper": "3", "centered": "6"}.get(fit, "2")
