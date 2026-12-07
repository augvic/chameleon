from pathlib import Path

from ....catalog import IconThemes
from ....configuration import Configuration


class SystemCursorTheme:
    """Login screens run as their own user and cannot read the user's home, so a cursor theme found only there (and
    the themes it inherits from) must be copied to the system icon folder."""

    def __init__(self, configuration: Configuration, icon_themes: IconThemes) -> None:
        self.home = configuration.home
        self.icon_themes = icon_themes

    def folders_to_copy(self, theme: str) -> list[Path]:
        if not theme:
            return []
        folders: list[Path] = []
        for name in self.icon_themes.inheritance_chain(theme):
            locations = self.icon_themes.locations(name)
            if locations and all(location.is_relative_to(self.home) for location in locations):
                folders.append(locations[0])
        return folders
