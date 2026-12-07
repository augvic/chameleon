from dataclasses import dataclass

DEFAULT_SHORTCUT = "Meta+Alt+P"


@dataclass(frozen=True)
class QuickSwitch:
    """The keyboard shortcut that opens the profile switcher, written in Qt's portable notation ("Meta+Alt+P")."""

    enabled: bool = True
    shortcut: str = DEFAULT_SHORTCUT
