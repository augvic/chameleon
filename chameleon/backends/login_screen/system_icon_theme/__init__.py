from pathlib import Path

from ....catalog import IconThemes
from ....configuration import Configuration


class SystemIconTheme:
    """Finds user-only icon and cursor themes, including their parents, for the greeter."""

    def __init__(self, configuration: Configuration, icon_themes: IconThemes) -> None:
        self.user_roots = (configuration.home, configuration.data_home / "icons")
        self.icon_themes = icon_themes

    def folders_to_copy(self, *themes: str) -> list[Path]:
        names = dict.fromkeys(name for theme in themes if theme for name in self.icon_themes.inheritance_chain(theme))
        folders: list[Path] = []
        for name in names:
            locations = self.icon_themes.locations(name)
            local = [location for location in locations if any(location.is_relative_to(root) for root in self.user_roots)]
            if local and all(location in local or (location / ".chameleon-copy").is_file() for location in locations):
                folders.append(local[0])
        return folders
