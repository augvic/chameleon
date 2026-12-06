from pathlib import Path

from ...configuration import Configuration
from ...environment import IniEditor
from ...models import Appearance, ToolkitChoices


class Kvantum:
    key = "kvantum"
    label = "Kvantum"
    description = "~/.config/Kvantum/kvantum.kvconfig: the Kvantum theme, when the Qt color scheme comes from Kvantum."

    def __init__(self, configuration: Configuration, ini_editor: IniEditor) -> None:
        self.path = configuration.config_home / "Kvantum" / "kvantum.kvconfig"
        self.ini_editor = ini_editor

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.path]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        if toolkits.kvantum_theme:
            self.ini_editor.update(self.path, "General", {"theme": toolkits.kvantum_theme})
