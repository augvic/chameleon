import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from ...backends import Backend
from ...configuration import Configuration
from ...models import BackupEntry

ORIGINAL_IDENTIFIER = "original"
AUTOMATIC_BACKUPS_KEPT = 15


class CreateBackup:
    def __init__(self, configuration: Configuration, backends: list[Backend]) -> None:
        self.configuration = configuration
        self.backends = backends

    def execute(self, label: str, is_original: bool = False, automatic: bool = False) -> BackupEntry:
        identifier = ORIGINAL_IDENTIFIER if is_original else self.new_identifier()
        directory = self.configuration.backups_directory / identifier
        if directory.exists():
            shutil.rmtree(directory)
        (directory / "files").mkdir(parents=True)
        created_at = datetime.now().isoformat(timespec="seconds")
        manifest = {
            "identifier": identifier,
            "created_at": created_at,
            "label": label,
            "is_original": is_original,
            "automatic": automatic,
            "files": self.copy_files(directory / "files"),
            "settings": {backend.key: backend.snapshot_settings() for backend in self.backends if backend.is_available()},
        }
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if automatic:
            self.prune_automatic()
        return BackupEntry(identifier, created_at, label, is_original, directory)

    def new_identifier(self) -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S-") + f"{time.monotonic_ns() % 1_000_000:06d}"

    def copy_files(self, destination: Path) -> list[dict[str, object]]:
        records: list[dict[str, object]] = []
        seen: set[Path] = set()
        for backend in self.backends:
            for path in backend.managed_files():
                if path in seen:
                    continue
                seen.add(path)
                stored = f"{len(records):04d}"
                exists = path.is_file()
                if exists:
                    shutil.copy2(path, destination / stored)
                records.append({"path": str(path), "existed": exists, "stored": stored})
        return records

    def prune_automatic(self) -> None:
        automatic: list[Path] = []
        for manifest_path in sorted(self.configuration.backups_directory.glob("*/manifest.json")):
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(manifest, dict) and manifest.get("automatic") is True:
                automatic.append(manifest_path.parent)
        for directory in automatic[:-AUTOMATIC_BACKUPS_KEPT]:
            shutil.rmtree(directory, ignore_errors=True)
