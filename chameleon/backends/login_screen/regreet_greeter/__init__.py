from ....configuration import Configuration
from ....models import Appearance, DisplayManager, LoginScreenChanges
from ....palette import AccentStylesheet


class RegreetGreeter:
    """ReGreet names its cursor theme in regreet.toml and loads /etc/greetd/regreet.css over its GTK 4 theme."""

    def __init__(self, configuration: Configuration, display_manager: DisplayManager, accent_stylesheet: AccentStylesheet) -> None:
        self.stylesheet = configuration.system_root / "etc/greetd/regreet.css"
        self.display_manager = display_manager
        self.accent_stylesheet = accent_stylesheet

    def add(self, changes: LoginScreenChanges, appearance: Appearance) -> None:
        config_path = self.display_manager.config_path
        if appearance.cursors.theme and config_path is not None:
            changes.set(config_path, "GTK", {"cursor_theme_name": f'"{appearance.cursors.theme}"'})
        changes.stylesheet_blocks[self.stylesheet] = "\n".join(self.accent_stylesheet.gtk4_rules(appearance.colors.accent))
