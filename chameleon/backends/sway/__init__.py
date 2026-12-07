from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner, ManagedBlock
from ...models import Appearance, Desktop, ToolkitChoices


class Sway:
    """Sway draws the pointer with its seat's cursor theme, which swaylock shows as well."""

    key = "sway"
    label = "Sway"
    description = "~/.config/sway/config: the seat cursor theme, also changed in the running session."

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner) -> None:
        self.path = configuration.config_home / "sway" / "config"
        self.desktop = desktop
        self.command_runner = command_runner
        # Its own marker: the wallpaper keeps a separate block in the same file.
        self.managed_block = ManagedBlock(f"{configuration.managed_marker}-cursor")

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.path]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        if not appearance.cursors.theme:
            return
        theme, size = appearance.cursors.theme, str(appearance.cursors.size)
        # Creating the config ourselves would stop Sway from using its default one.
        if self.path.is_file():
            self.managed_block.write(self.path, f"seat * xcursor_theme {theme} {size}")
        if self.desktop.is_any("sway"):
            self.command_runner.run(["swaymsg", "seat", "*", "xcursor_theme", theme, size])
