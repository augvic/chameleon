from pathlib import Path

from ...configuration import Configuration
from ...environment import IniEditor
from ...models import Appearance, ToolkitChoices


class CursorFallback:
    key = "cursor_fallback"
    label = "Default cursor (X11/XWayland)"
    description = "~/.icons/default/index.theme, the cursor used where nothing else is configured."

    def __init__(self, configuration: Configuration, ini_editor: IniEditor) -> None:
        self.paths = [
            configuration.home / ".icons" / "default" / "index.theme",
            configuration.data_home / "icons" / "default" / "index.theme",
        ]
        self.ini_editor = ini_editor

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return list(self.paths)

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        if not appearance.cursors.theme:
            return
        for path in self.paths:
            self.ini_editor.update(path, "Icon Theme", {"Name": "Default", "Comment": "Default cursor theme", "Inherits": appearance.cursors.theme})
