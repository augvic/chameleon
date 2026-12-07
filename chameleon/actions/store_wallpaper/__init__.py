import hashlib
import shutil
from pathlib import Path

from ...catalog import Wallpapers
from ...catalog.wallpapers import IMAGE_SUFFIXES
from ...configuration import Configuration
from ...errors import SafeError


class StoreWallpaper:
    """Keeps a picked image where wallpapers belong, so moving or deleting the original never breaks the desktop."""

    def __init__(self, configuration: Configuration, wallpapers: Wallpapers) -> None:
        self.directory = configuration.wallpapers_directory
        self.wallpapers = wallpapers

    def execute(self, source: Path) -> Path:
        if source.suffix.lower() not in IMAGE_SUFFIXES or not source.is_file():
            raise SafeError(f"{source.name} is not an image Chameleon can use as a wallpaper.")
        if self.wallpapers.is_known(source):
            return source
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / source.name
        if target.exists() and target.read_bytes() != source.read_bytes():
            target = self.directory / f"{source.stem}-{hashlib.sha1(source.read_bytes()).hexdigest()[:8]}{source.suffix}"
        shutil.copy2(source, target)
        return target
