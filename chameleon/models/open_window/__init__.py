from dataclasses import dataclass


@dataclass(frozen=True)
class OpenWindow:
    """One app window as GNOME Shell reports it: whose it is, and where. app is the app's desktop entry id, and
    workspace the index of its workspace."""

    app: str
    pid: int
    x: int
    y: int
    width: int
    height: int
    workspace: str = ""
    maximized: bool = False
    fullscreen: bool = False
    minimized: bool = False
