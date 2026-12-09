from dataclasses import dataclass


@dataclass(frozen=True)
class OpenWindow:
    """One app window as the desktop reports it: whose it is, and where. app is the desktop's own name for the app
    (a desktop entry on GNOME and KDE, a window class or app id on Hyprland and Sway); workspace is the desktop's own
    name for it (an index, an id or a name); floating is False for windows a tiling layout places itself."""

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
    floating: bool = True
