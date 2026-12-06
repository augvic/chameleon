from pathlib import Path

from ...configuration import Configuration
from ...environment import ManagedBlock
from ...formatting import FontFormatter
from ...models import Appearance, FontSpec, ToolkitChoices
from .foot import Foot
from .ghostty import Ghostty
from .kitty import Kitty


class AppFonts:
    key = "app_fonts"
    label = "Application fonts"
    description = "Per-application fonts for terminals that keep their own font settings (kitty, foot, Ghostty)."

    def __init__(self, configuration: Configuration, managed_block: ManagedBlock, font_formatter: FontFormatter) -> None:
        self.applications: dict[str, Kitty | Foot | Ghostty] = {
            "kitty": Kitty(configuration, managed_block, font_formatter),
            "foot": Foot(configuration, managed_block, font_formatter),
            "ghostty": Ghostty(configuration, managed_block, font_formatter),
        }

    def supported(self) -> list[str]:
        return list(self.applications)

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [path for application in self.applications.values() for path in application.managed_files()]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        for app_font in appearance.fonts.app_fonts:
            application = self.applications.get(app_font.application)
            if application is not None:
                application.apply(FontSpec(app_font.font.family, app_font.font.size))


__all__ = ["AppFonts", "Foot", "Ghostty", "Kitty"]
