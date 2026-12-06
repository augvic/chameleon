from pathlib import Path
from typing import Protocol

from ...models import Appearance, ToolkitChoices


class Backend(Protocol):
    """One configuration target: a toolkit, a desktop or an application that reads appearance settings."""

    key: str
    label: str
    description: str

    def is_available(self) -> bool: ...

    def managed_files(self) -> list[Path]: ...

    def snapshot_settings(self) -> dict[str, str]: ...

    def restore_settings(self, values: dict[str, str]) -> None: ...

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None: ...
