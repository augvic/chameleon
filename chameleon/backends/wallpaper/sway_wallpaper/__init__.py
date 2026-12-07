from pathlib import Path

from ....configuration import Configuration
from ....environment import CommandRunner, ManagedBlock
from ....models import Desktop

MODES: dict[str, str] = {"zoom": "fill", "scaled": "fit", "stretched": "stretch", "centered": "center", "wallpaper": "tile", "spanned": "fill"}


class SwayWallpaper:
    """Sway sets the background per output; swaylock reads its own config file."""

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner, managed_block: ManagedBlock) -> None:
        self.sway_configuration = configuration.config_home / "sway" / "config"
        self.swaylock_configuration = configuration.config_home / "swaylock" / "config"
        self.desktop = desktop
        self.command_runner = command_runner
        self.managed_block = managed_block

    def managed_files(self) -> list[Path]:
        return [self.sway_configuration, self.swaylock_configuration]

    def apply(self, desktop: Path, lock_screen: Path, fit: str) -> None:
        mode = MODES.get(fit, "fill")
        if self.sway_configuration.is_file():
            self.managed_block.write(self.sway_configuration, f'output * bg "{desktop}" {mode}')
        self.managed_block.write(self.swaylock_configuration, f"image={lock_screen}\nscaling={mode}")
        if self.desktop.is_any("sway"):
            self.command_runner.run(["swaymsg", "output", "*", "bg", str(desktop), mode])
