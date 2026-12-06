import shutil

from ...configuration import Configuration
from ...errors import BackupNotFoundError, SafeError
from ..create_backup import ORIGINAL_IDENTIFIER


class DeleteBackup:
    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def execute(self, identifier: str) -> None:
        if identifier == ORIGINAL_IDENTIFIER:
            raise SafeError("The original configuration backup is kept so you can always go back.")
        directory = self.configuration.backups_directory / identifier
        if not (directory / "manifest.json").is_file():
            raise BackupNotFoundError(f"Backup '{identifier}' does not exist.")
        shutil.rmtree(directory)
