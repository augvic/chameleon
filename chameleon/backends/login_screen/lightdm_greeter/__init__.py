from ....models import Appearance, DisplayManager, LoginScreenChanges
from ....palette import AccentStylesheet

# The section each greeter reads its settings from.
SECTIONS: dict[str, str] = {"lightdm-gtk-greeter": "greeter", "lightdm-slick-greeter": "Greeter"}


class LightdmGreeter:
    """LightDM's GTK and Slick greeters name a cursor theme in their config, and, being GTK 3 programs, read the
    lightdm user's gtk.css, where the accent color goes."""

    def __init__(self, display_manager: DisplayManager, accent_stylesheet: AccentStylesheet) -> None:
        self.display_manager = display_manager
        self.accent_stylesheet = accent_stylesheet

    def add(self, changes: LoginScreenChanges, appearance: Appearance) -> None:
        config_path = self.display_manager.config_path
        if appearance.cursors.theme and config_path is not None:
            values = {"cursor-theme-name": appearance.cursors.theme, "cursor-theme-size": str(appearance.cursors.size)}
            changes.set(config_path, SECTIONS[self.display_manager.greeter], values)
        home = self.display_manager.greeter_home
        if home is None:
            return
        stylesheet = home / ".config/gtk-3.0/gtk.css"
        changes.files[stylesheet] = "\n".join(self.accent_stylesheet.gtk3_rules(appearance.colors.accent)) + "\n"
        changes.owners[stylesheet] = (self.display_manager.greeter_user, home)
