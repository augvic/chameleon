import configparser
import shlex
from pathlib import Path

from ...configuration import Configuration
from ...models import DesktopEntry

# Exec field codes (%f, %U, ...) stand for files and URLs the menu would pass; a reopened app gets none.
FIELD_CODE_PREFIX = "%"


class DesktopEntries:
    """Finds the .desktop file of an app from the name a desktop gives it: a desktop entry id (GNOME, KDE) or a
    window class or app id (Hyprland, Sway), which usually is the entry's name or its StartupWMClass."""

    def __init__(self, configuration: Configuration) -> None:
        self.roots = [configuration.data_home / "applications", *(directory / "applications" for directory in configuration.data_dirs)]

    def find(self, app: str) -> DesktopEntry | None:
        stem = app.removesuffix(".desktop")
        for root in self.roots:
            entry = self.read(root / f"{stem}.desktop")
            if entry is not None:
                return entry
        folded = stem.lower()
        for root in self.roots:
            for path in sorted(root.glob("*.desktop")) if root.is_dir() else []:
                if path.stem.lower() == folded or path.stem.lower().rsplit(".", 1)[-1] == folded:
                    entry = self.read(path)
                    if entry is not None:
                        return entry
                entry = self.read(path)
                if entry is not None and self.window_class(path).lower() == folded:
                    return entry
        return None

    def window_class(self, path: Path) -> str:
        section = self.section(path)
        return section.get("StartupWMClass", "") if section is not None else ""

    def section(self, path: Path) -> configparser.SectionProxy | None:
        if not path.is_file():
            return None
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.optionxform = str  # type: ignore[assignment, method-assign]
        try:
            parser.read(path, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError):
            return None
        return parser["Desktop Entry"] if parser.has_section("Desktop Entry") else None

    def read(self, path: Path) -> DesktopEntry | None:
        section = self.section(path)
        if section is None or section.get("Type", "Application") != "Application" or not section.get("Exec"):
            return None
        try:
            words = shlex.split(section["Exec"])
        except ValueError:
            return None
        command = tuple(word for word in words if not word.startswith(FIELD_CODE_PREFIX))
        categories = tuple(category for category in section.get("Categories", "").split(";") if category)
        return DesktopEntry(
            identifier=path.name, path=path, name=section.get("Name", path.stem), command=command, categories=categories,
            terminal=section.get("Terminal", "false").strip().lower() == "true",
        )
