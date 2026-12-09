from ...environment import Environment
from ...models import AddOn
from ..gtk_themes import GtkThemes
from ..kvantum_themes import KvantumThemes
from ..qt_platform_themes import QtPlatformThemes
from ..qt_styles import QtStyles

# Where the Tiling My GNOME extension is released, packed for gnome-extensions.
TILING_MY_GNOME = "tiling-my-gnome@augvic"
TILING_MY_GNOME_RELEASE = f"https://github.com/augvic/tiling-my-gnome/releases/latest/download/{TILING_MY_GNOME}.shell-extension.zip"
USER_THEME = "user-theme@gnome-shell-extensions.gcampax.github.com"
BLUR_MY_SHELL = "blur-my-shell@aunetx"


class AddOns:
    """The add-ons missing from GNOME that Chameleon could do more with and can install: only those that matter (a Qt
    platform theme only when none is installed) and that the distribution or GNOME can provide."""

    def __init__(
        self, environment: Environment, gtk_themes: GtkThemes, kvantum_themes: KvantumThemes, qt_platform_themes: QtPlatformThemes, qt_styles: QtStyles,
    ) -> None:
        self.environment = environment
        self.gtk_themes = gtk_themes
        self.kvantum_themes = kvantum_themes
        self.qt_platform_themes = qt_platform_themes
        self.qt_styles = qt_styles

    def missing(self) -> list[AddOn]:
        candidates: list[tuple[AddOn, bool]] = [
            (AddOn("kvantum", "Kvantum", "See-through Qt windows in translucent color schemes", "package"), not self.kvantum_themes.style_installed()),
            (AddOn("adw-gtk3", "adw-gtk3", "Color schemes on GTK 3 apps, changing their look while they are open", "package"), self.gtk_themes.find("adw-gtk3") is None),
            (AddOn("qt6ct", "qt6ct", "Color schemes, icons and fonts in Qt apps", "package"), not self.qt_platform_themes.recommended()),
            (AddOn("breeze", "Breeze", "KDE's style for Qt apps in opaque color schemes", "package"), self.qt_styles.preferred() != "Breeze"),
            (AddOn(USER_THEME, "User Themes", "GNOME's overview and panel in the color scheme", "extension"), not self.environment.user_theme_settings.is_available()),
            (AddOn(BLUR_MY_SHELL, "Blur my Shell", "Blur behind translucent windows, the panel and the overview", "extension"), not self.environment.blur_settings.is_available()),
            (AddOn(TILING_MY_GNOME, "Tiling My GNOME", "Window border colors", "release"), not self.environment.tiling_settings.is_available()),
        ]
        installer = self.environment.package_installer
        return [add_on for add_on, absent in candidates if absent and (add_on.kind != "package" or installer.can_install(add_on.key))]
