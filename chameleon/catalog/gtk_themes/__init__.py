from pathlib import Path

from ...models import ThemeEntry
from ..theme_directories import ThemeDirectories

TOOLKIT_FOLDERS = ("gtk-2.0", "gtk-3.0", "gtk-4.0")
# Only what GTK 3 itself can load by name; its dark Adwaita is "Adwaita" plus gtk-application-prefer-dark-theme.
BUILTIN_THEMES = ("Adwaita", "HighContrast")
KEY_BINDING_FILES = frozenset({"gtk-keys.css", "gtkrc-keys", "gtkrc.hildon"})


class GtkThemes:
    """Installed GTK themes and which GTK versions each one styles."""

    def __init__(self, theme_directories: ThemeDirectories) -> None:
        self.theme_directories = theme_directories

    def available(self) -> list[ThemeEntry]:
        found: dict[str, ThemeEntry] = {}
        for root in self.theme_directories.theme_roots():
            for candidate in sorted(root.iterdir()):
                if candidate.name in found or not candidate.is_dir():
                    continue
                capabilities = frozenset(folder for folder in TOOLKIT_FOLDERS if self.styles_toolkit(candidate / folder))
                if capabilities:
                    found[candidate.name] = ThemeEntry(candidate.name, candidate, capabilities)
        for builtin in BUILTIN_THEMES:
            found.setdefault(builtin, ThemeEntry(builtin, Path("/"), frozenset({"gtk-3.0", "gtk-4.0", "builtin"})))
        return sorted(found.values(), key=lambda entry: entry.name.lower())

    def styles_toolkit(self, folder: Path) -> bool:
        """Key-binding themes (Emacs, Default) only ship gtk-keys.css and draw nothing."""
        return folder.is_dir() and any(child.name not in KEY_BINDING_FILES for child in folder.iterdir())

    def find(self, name: str) -> ThemeEntry | None:
        return next((entry for entry in self.available() if entry.name == name), None)
