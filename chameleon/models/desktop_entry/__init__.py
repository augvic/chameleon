from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DesktopEntry:
    """An installed app's .desktop file: how menus show it and start it."""

    identifier: str
    path: Path
    name: str
    command: tuple[str, ...]
    categories: tuple[str, ...]
    terminal: bool = False
