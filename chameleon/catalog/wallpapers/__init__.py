from pathlib import Path

from ...configuration import Configuration

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".jxl", ".svg", ".bmp"})
MAXIMUM_DEPTH = 3
MAXIMUM_IMAGES = 300


class Wallpapers:
    """Images already on the system that make good wallpapers: the user's and the distribution's backgrounds."""

    def __init__(self, configuration: Configuration) -> None:
        self.roots = [configuration.data_home / "backgrounds", *(directory / "backgrounds" for directory in configuration.data_dirs)]

    def available(self) -> list[Path]:
        found: list[Path] = []
        seen: set[Path] = set()
        for root in self.roots:
            for image in self.images_in(root, 0):
                resolved = image.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(image)
                if len(found) >= MAXIMUM_IMAGES:
                    return found
        return found

    def images_in(self, directory: Path, depth: int) -> list[Path]:
        if depth > MAXIMUM_DEPTH or not directory.is_dir():
            return []
        images: list[Path] = []
        for entry in sorted(directory.iterdir()):
            if entry.is_dir():
                images += self.images_in(entry, depth + 1)
            elif entry.suffix.lower() in IMAGE_SUFFIXES:
                images.append(entry)
        return images

    def is_known(self, path: Path) -> bool:
        return any(root in path.parents for root in self.roots)
