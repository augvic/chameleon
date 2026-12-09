from dataclasses import dataclass


@dataclass(frozen=True)
class AppProcess:
    """A process the desktop started as an app: app is the app id its systemd scope names (a desktop entry id, as
    GNOME, KDE and Flatpak launch apps), command its own command line, and dbus_activated True when D-Bus started
    it on demand (D-Bus starts it again when it is next needed)."""

    pid: int
    app: str
    command: tuple[str, ...]
    dbus_activated: bool = False
