import json
import logging
import shutil
from pathlib import Path

from ...backends import Backend
from ...configuration import Configuration
from ...errors import BackupNotFoundError

logger = logging.getLogger(__name__)


class RestoreBackup:
    def __init__(self, configuration: Configuration, backends: list[Backend]) -> None:
        self.configuration = configuration
        self.backends = backends

    def execute(self, identifier: str) -> None:
        directory = self.configuration.backups_directory / identifier
        manifest_path = directory / "manifest.json"
        if not manifest_path.is_file():
            raise BackupNotFoundError(f"Backup '{identifier}' does not exist.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.restore_files(directory / "files", manifest.get("files", []))
        self.restore_settings(manifest.get("settings", {}))

    def restore_files(self, stored_directory: Path, records: list[dict[str, object]]) -> None:
        for record in records:
            target = Path(str(record["path"]))
            if record.get("existed") is True:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(stored_directory / str(record["stored"]), target)
            elif target.is_file():
                target.unlink()

    def restore_settings(self, settings: dict[str, dict[str, str]]) -> None:
        for backend in self.backends:
            if backend.key in settings and backend.is_available():
                try:
                    backend.restore_settings(settings[backend.key])
                except Exception:
                    logger.exception("Could not restore settings of %s", backend.key)
