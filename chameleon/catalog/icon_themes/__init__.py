import configparser
from pathlib import Path

from ...models import ThemeEntry
from ..theme_directories import ThemeDirectories


class IconThemes:
    def __init__(self, theme_directories: ThemeDirectories) -> None:
        self.theme_directories = theme_directories

    def all_entries(self) -> list[ThemeEntry]:
        found: dict[str, ThemeEntry] = {}
        for root in self.theme_directories.icon_roots():
            for candidate in sorted(root.iterdir()):
                if candidate.name in found or not candidate.is_dir() or candidate.name == "default":
                    continue
                capabilities: set[str] = set()
                index = self.read_index(candidate)
                if (
                    index is not None
                    and not index.has_option("Icon Theme", "X-Chameleon-Base")
                    and index.get("Icon Theme", "Directories", fallback="").strip()
                ):
                    capabilities.add("icons")
                if (candidate / "cursors").is_dir():
                    capabilities.add("cursors")
                if capabilities:
                    found[candidate.name] = ThemeEntry(candidate.name, candidate, frozenset(capabilities))
        return sorted(found.values(), key=lambda entry: entry.name.lower())

    def available(self) -> list[ThemeEntry]:
        return [entry for entry in self.all_entries() if entry.supports("icons") and entry.name != "hicolor"]

    def find(self, name: str) -> ThemeEntry | None:
        return next((entry for entry in self.all_entries() if entry.name == name), None)

    def locations(self, name: str) -> list[Path]:
        return [root / name for root in self.theme_directories.icon_roots() if (root / name).is_dir()]

    def generated_base(self, name: str) -> str:
        for location in self.locations(name):
            index = self.read_index(location)
            if index is not None:
                return index.get("Icon Theme", "X-Chameleon-Base", fallback="")
        return ""

    def read_index(self, theme_path: Path) -> configparser.ConfigParser | None:
        index_path = theme_path / "index.theme"
        if not index_path.is_file():
            return None
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.optionxform = str  # type: ignore[assignment, method-assign]
        try:
            parser.read(index_path, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError):
            return None
        return parser

    def parents(self, name: str) -> list[str]:
        for location in self.locations(name):
            index = self.read_index(location)
            if index is not None and index.has_option("Icon Theme", "Inherits"):
                return [parent.strip() for parent in index.get("Icon Theme", "Inherits").split(",") if parent.strip()]
        return []

    def inheritance_chain(self, name: str, limit: int = 6) -> list[str]:
        chain: list[str] = []
        queue = [name]
        while queue and len(chain) < limit:
            current = queue.pop(0)
            if current in chain:
                continue
            chain.append(current)
            queue.extend(self.parents(current))
        if "hicolor" not in chain:
            chain.append("hicolor")
        return chain
