from ....configuration import Configuration
from ....models import Appearance, DisplayManager, LoginScreenChanges
from ...kde_scheme_writer.color_scheme_composer import ColorSchemeComposer

LOGIN_SCHEME = "ChameleonLogin"
# KDE's own default colors, so the login screen only changes its accent.
BASE_SCHEME = "BreezeLight"


class SddmGreeter:
    """SDDM takes the cursor from its own configuration; its Breeze theme takes colors from the sddm user's KDE
    settings, the same files Plasma's "Apply Plasma Settings" button writes there."""

    def __init__(self, configuration: Configuration, display_manager: DisplayManager, composer: ColorSchemeComposer) -> None:
        # Files in sddm.conf.d are read in name order, the later ones winning over KDE's kde_settings.conf.
        self.cursor_settings = configuration.system_root / "etc/sddm.conf.d/zz-chameleon.conf"
        self.display_manager = display_manager
        self.composer = composer

    def add(self, changes: LoginScreenChanges, appearance: Appearance) -> None:
        if appearance.cursors.theme:
            changes.files[self.cursor_settings] = f"[Theme]\nCursorTheme={appearance.cursors.theme}\nCursorSize={appearance.cursors.size}\n"
        home = self.display_manager.greeter_home
        if home is None:
            return
        sections = self.composer.compose(BASE_SCHEME, appearance.colors.accent)
        sections["General"].update({"Name": LOGIN_SCHEME, "ColorScheme": LOGIN_SCHEME})
        colors = self.composer.render(sections)
        # Older readers take the colors from kdeglobals itself, KDE Frameworks 6 from the scheme file it names.
        for target in (home / ".config/kdeglobals", home / f".local/share/color-schemes/{LOGIN_SCHEME}.colors"):
            changes.files[target] = colors
            changes.owners[target] = (self.display_manager.greeter_user, home)
