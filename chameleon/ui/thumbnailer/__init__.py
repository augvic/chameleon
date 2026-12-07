import configparser
import hashlib
import shlex
from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPixmap

from ...configuration import Configuration
from ...environment import CommandRunner

THUMBNAILER_DIRECTORIES = (Path("/usr/share/thumbnailers"), Path("/usr/local/share/thumbnailers"))
MIME_TYPES: dict[str, str] = {
    ".jxl": "image/jxl",
    ".heic": "image/heif",
    ".heif": "image/heif",
    ".avif": "image/avif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}
SYSTEM_THUMBNAIL_SIZE = 512


class Thumbnailer:
    """Small, cropped previews of large images, decoded at reduced size so a gallery of 4K wallpapers stays quick.
    Formats the bundled Qt cannot read (JPEG XL, HEIF…) go through the desktop's own thumbnailers."""

    def __init__(self, configuration: Configuration, command_runner: CommandRunner) -> None:
        self.cache_directory = configuration.cache_home / "chameleon" / "thumbnails"
        self.command_runner = command_runner
        self.cache: dict[tuple[str, int, int], QPixmap] = {}
        # Built once, before any worker thread reads it.
        self.system_thumbnailers = self.find_thumbnailers()

    def thumbnail(self, path: Path, size: QSize) -> QPixmap:
        key = (str(path), size.width(), size.height())
        if key not in self.cache:
            self.cache[key] = self.crop(self.decode(path, size), size)
        return self.cache[key]

    def cached(self, path: Path, size: QSize) -> QPixmap | None:
        return self.cache.get((str(path), size.width(), size.height()))

    def store(self, path: Path, size: QSize, image: QImage) -> QPixmap:
        """Turns an image decoded off the GUI thread into the cached pixmap; pixmaps may only be made on the GUI thread."""
        pixmap = self.crop(image, size)
        self.cache[(str(path), size.width(), size.height())] = pixmap
        return pixmap

    def decode(self, path: Path, size: QSize) -> QImage:
        image = self.read(path, size)
        if image.isNull():
            fallback = self.system_thumbnail(path)
            if fallback is not None:
                image = self.read(fallback, size)
        return image

    def read(self, path: Path, size: QSize) -> QImage:
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        original = reader.size()
        if original.isValid():
            reader.setScaledSize(original.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
        image = reader.read()
        if not image.isNull() and (image.width() < size.width() or image.height() < size.height()):
            image = image.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        return image

    def crop(self, image: QImage, size: QSize) -> QPixmap:
        if image.isNull():
            placeholder = QPixmap(size)
            placeholder.fill(Qt.GlobalColor.darkGray)
            return placeholder
        left = max(0, (image.width() - size.width()) // 2)
        top = max(0, (image.height() - size.height()) // 2)
        return QPixmap.fromImage(image.copy(QRect(left, top, size.width(), size.height())))

    def system_thumbnail(self, path: Path) -> Path | None:
        command = self.system_thumbnailers.get(MIME_TYPES.get(path.suffix.lower(), ""))
        if command is None:
            return None
        output = self.cache_directory / f"{hashlib.md5(str(path).encode()).hexdigest()}.png"
        if output.is_file() and output.stat().st_mtime >= path.stat().st_mtime:
            return output
        self.cache_directory.mkdir(parents=True, exist_ok=True)
        replacements = {"%i": str(path), "%u": path.as_uri(), "%o": str(output), "%s": str(SYSTEM_THUMBNAIL_SIZE)}
        arguments = [replacements.get(argument, argument) for argument in shlex.split(command)]
        return output if self.command_runner.run(arguments).succeeded and output.is_file() else None

    def find_thumbnailers(self) -> dict[str, str]:
        """MIME type → Exec line of the installed freedesktop thumbnailers."""
        thumbnailers: dict[str, str] = {}
        for directory in THUMBNAILER_DIRECTORIES:
            for entry in sorted(directory.glob("*.thumbnailer")) if directory.is_dir() else []:
                parser = configparser.ConfigParser(interpolation=None, strict=False)
                try:
                    parser.read(entry, encoding="utf-8")
                except configparser.Error:
                    continue
                command = parser.get("Thumbnailer Entry", "Exec", fallback="")
                for mime in parser.get("Thumbnailer Entry", "MimeType", fallback="").split(";"):
                    if mime and command:
                        thumbnailers.setdefault(mime.strip(), command)
        return thumbnailers
