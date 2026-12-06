from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProfileEntry:
    name: str
    path: Path
