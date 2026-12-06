from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BackupEntry:
    identifier: str
    created_at: str
    label: str
    is_original: bool
    path: Path
