from pathlib import Path

from ..icon_themes import IconThemes

EXTENSIONS = (".svg", ".png", ".xpm")


class IconLookup:
    def __init__(self, icon_themes: IconThemes) -> None:
        self.icon_themes = icon_themes
        self.cache: dict[tuple[str, str, int], Path | None] = {}

    def find(self, theme: str, names: tuple[str, ...], size: int = 48) -> Path | None:
        key = (theme, "|".join(names), size)
        if key not in self.cache:
            self.cache[key] = self.search(theme, names, size)
        return self.cache[key]

    def search(self, theme: str, names: tuple[str, ...], size: int) -> Path | None:
        for theme_name in self.icon_themes.inheritance_chain(theme):
            for location in self.icon_themes.locations(theme_name):
                match = self.search_location(location, names, size)
                if match is not None:
                    return match
        return None

    def search_location(self, location: Path, names: tuple[str, ...], size: int) -> Path | None:
        index = self.icon_themes.read_index(location)
        if index is None:
            return None
        directories = [entry.strip() for entry in index.get("Icon Theme", "Directories", fallback="").split(",") if entry.strip()]
        ranked = sorted(directories, key=lambda directory: self.distance(index.get(directory, "Size", fallback="0"), size))
        for name in names:
            for directory in ranked:
                for extension in EXTENSIONS:
                    candidate = location / directory / f"{name}{extension}"
                    if candidate.is_file():
                        return candidate
        return None

    def distance(self, raw_size: str, size: int) -> int:
        try:
            return abs(int(raw_size) - size)
        except ValueError:
            return 10_000

    def clear(self) -> None:
        self.cache.clear()
