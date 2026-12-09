from dataclasses import dataclass
from pathlib import Path

from ..open_window import OpenWindow


@dataclass(frozen=True)
class AppRelaunch:
    """An app to close and open again, with the desktop entry that starts it and the windows to put back. pids are
    its processes; an app running in the background has no windows, and command then starts it in the background
    again (empty when it is simply opened anew the next time it is used)."""

    app: str
    name: str
    desktop_file: Path
    command: tuple[str, ...]
    windows: tuple[OpenWindow, ...]
    pids: tuple[int, ...] = ()
    background: bool = False
