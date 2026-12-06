from pathlib import Path

from ....configuration import Configuration
from ....environment import ManagedBlock
from ....formatting import FontFormatter
from ....models import FontSpec


class Kitty:
    def __init__(self, configuration: Configuration, managed_block: ManagedBlock, font_formatter: FontFormatter) -> None:
        self.directory = configuration.config_home / "kitty"
        self.managed_block = managed_block
        self.font_formatter = font_formatter

    def managed_files(self) -> list[Path]:
        return [self.directory / "kitty.conf"]

    def apply(self, font: FontSpec) -> None:
        content = f"font_family {font.family}\nfont_size {self.font_formatter.size_text(font.size)}"
        self.managed_block.write(self.directory / "kitty.conf", content)
