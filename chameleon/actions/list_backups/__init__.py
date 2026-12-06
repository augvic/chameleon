import json

from ...configuration import Configuration
from ...models import BackupEntry


class ListBackups:
    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def execute(self) -> list[BackupEntry]:
        entries: list[BackupEntry] = []
        if not self.configuration.backups_directory.is_dir():
            return entries
        for manifest_path in self.configuration.backups_directory.glob("*/manifest.json"):
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(manifest, dict):
                continue
            entries.append(
                BackupEntry(
                    identifier=str(manifest.get("identifier", manifest_path.parent.name)),
                    created_at=str(manifest.get("created_at", "")),
                    label=str(manifest.get("label", "")),
                    is_original=manifest.get("is_original") is True,
                    path=manifest_path.parent,
                )
            )
        return sorted(entries, key=lambda entry: (not entry.is_original, entry.created_at), reverse=False)

    def has_original(self) -> bool:
        return any(entry.is_original for entry in self.execute())
