from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DisplayManager:
    """The login screen service, and what Chameleon can set on it: the background, and the cursor and accent color."""

    key: str
    label: str
    greeter: str
    supports_background: bool
    reason: str = ""
    config_path: Path | None = None
    supports_appearance: bool = False
    # The user the login screen runs as, and that user's home, for settings read from there.
    greeter_user: str = ""
    greeter_home: Path | None = None
