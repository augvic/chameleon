from pathlib import Path

from ....configuration import Configuration
from ....environment import CommandRunner, ManagedBlock
from ....models import Desktop


class HyprlandWallpaper:
    """hyprpaper (or swww, when its daemon runs) draws the desktop; hyprlock draws the lock screen."""

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner, managed_block: ManagedBlock) -> None:
        self.directory = configuration.config_home / "hypr"
        self.desktop = desktop
        self.command_runner = command_runner
        self.managed_block = managed_block

    def managed_files(self) -> list[Path]:
        return [self.directory / "hyprpaper.conf", self.directory / "hyprlock.conf"]

    def apply(self, desktop: Path, lock_screen: Path, fit: str) -> None:
        target = f"contain:{desktop}" if fit == "scaled" else str(desktop)
        self.managed_block.write(self.directory / "hyprpaper.conf", f"preload = {desktop}\nwallpaper = , {target}")
        lock_configuration = self.directory / "hyprlock.conf"
        # A hyprlock.conf written from scratch would have no password field, so only an existing one is touched.
        if lock_configuration.is_file():
            self.managed_block.write(lock_configuration, f"background {{\n    monitor =\n    path = {lock_screen}\n}}")
        if self.desktop.is_any("hyprland"):
            self.command_runner.run(["hyprctl", "hyprpaper", "reload", f",{target}"])
            if self.command_runner.run(["swww", "query"]).succeeded:
                self.command_runner.run(["swww", "img", str(desktop)])
