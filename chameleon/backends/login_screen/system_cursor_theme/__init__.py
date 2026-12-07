from ....catalog import IconThemes
from ....configuration import Configuration
from ....models import LoginScreenChanges


class SystemCursorTheme:
    """Login screens run as their own user and cannot read the user's home, so a cursor theme found only there (and
    the themes it inherits from) is copied to the system icon folder."""

    def __init__(self, configuration: Configuration, icon_themes: IconThemes) -> None:
        self.home = configuration.home
        self.system_icons = configuration.system_root / "usr/share/icons"
        self.icon_themes = icon_themes

    def add(self, changes: LoginScreenChanges, theme: str) -> None:
        if not theme:
            return
        for name in self.icon_themes.inheritance_chain(theme):
            locations = self.icon_themes.locations(name)
            if locations and all(location.is_relative_to(self.home) for location in locations):
                changes.folders[self.system_icons / name] = locations[0]
