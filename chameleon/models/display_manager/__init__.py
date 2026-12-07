from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DisplayManager:
    """The login screen service, and whether Chameleon can set its background."""

    key: str
    label: str
    greeter: str
    supports_background: bool
    reason: str = ""
    config_path: Path | None = None
