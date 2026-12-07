from ....configuration import Configuration
from ....environment import CommandRunner, ManagedBlock
from ....models import Desktop


class SwayShortcut:
    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner, managed_block: ManagedBlock) -> None:
        self.configuration_file = configuration.config_home / "sway" / "config"
        self.desktop = desktop
        self.command_runner = command_runner
        self.managed_block = managed_block

    def register(self, binding: str, command: str) -> bool:
        if not self.configuration_file.is_file():
            return False
        self.managed_block.write(self.configuration_file, f"bindsym {binding} exec {command}")
        self.reload()
        return True

    def unregister(self) -> None:
        self.managed_block.remove(self.configuration_file)
        self.reload()

    def reload(self) -> None:
        if self.desktop.is_any("sway"):
            self.command_runner.run(["swaymsg", "reload"])
