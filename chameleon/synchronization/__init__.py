import copy

from ..catalog import CustomSchemes, IconFamilies, KdeColorSchemes, KvantumThemes, QtPlatformThemes, QtStyles
from ..models import Appearance, CustomScheme, Desktop, ToolkitChoices
from ..palette import CustomSchemeBuilder

GTK_THEME = "Adwaita"


class Synchronization:
    """Decides everything the user is not asked about, so every toolkit ends up coherent: the stock GTK theme in
    its light or dark form, and for Qt the chosen color scheme with the style and platform theme it needs (Kvantum's
    own style for Kvantum's schemes, Breeze otherwise), and for each toolkit the light or dark variant of the chosen
    icon theme, so icons always stand out from the background they are drawn on."""

    def __init__(
        self,
        desktop: Desktop,
        qt_styles: QtStyles,
        qt_platform_themes: QtPlatformThemes,
        kde_color_schemes: KdeColorSchemes,
        kvantum_themes: KvantumThemes,
        custom_schemes: CustomSchemes,
        custom_scheme_builder: CustomSchemeBuilder,
        icon_families: IconFamilies,
    ) -> None:
        self.desktop = desktop
        self.qt_styles = qt_styles
        self.qt_platform_themes = qt_platform_themes
        self.kde_color_schemes = kde_color_schemes
        self.kvantum_themes = kvantum_themes
        self.custom_schemes = custom_schemes
        self.custom_scheme_builder = custom_scheme_builder
        self.icon_families = icon_families

    def resolve(self, appearance: Appearance, effective_icon_theme: str | None = None) -> Appearance:
        resolved = copy.deepcopy(appearance)
        if effective_icon_theme:
            resolved.icons.theme = effective_icon_theme
        return resolved

    def toolkits(self, appearance: Appearance) -> ToolkitChoices:
        gtk_custom = self.gtk_custom(appearance.themes.gtk_color_scheme)
        gtk_dark = self.custom_scheme_builder.is_dark(gtk_custom) if gtk_custom else appearance.themes.gtk_color_scheme == "dark"
        scheme = self.qt_scheme(appearance.themes.qt_color_scheme)
        kvantum_theme = self.kvantum_theme(scheme)
        qt_dark = self.kde_color_schemes.is_dark(scheme)
        icons = appearance.icons.theme
        return ToolkitChoices(
            gtk_theme=GTK_THEME,
            gtk_dark=gtk_dark,
            desktop_color_scheme="prefer-dark" if gtk_dark else "prefer-light",
            qt_dark=qt_dark,
            qt_style="kvantum" if kvantum_theme else self.qt_styles.preferred(),
            qt_platform_theme=self.qt_platform_theme(),
            kde_color_scheme=scheme,
            kvantum_theme=kvantum_theme,
            gtk_custom=gtk_custom,
            gtk_icon_theme=self.icon_families.variant(icons, gtk_dark) if icons else "",
            qt_icon_theme=self.icon_families.variant(icons, qt_dark) if icons else "",
        )

    def custom_scheme_icon_theme(self, appearance: Appearance, scheme: CustomScheme) -> str:
        """The icon variant a custom scheme gets, for previews of a scheme still being edited."""
        icons = appearance.icons.theme
        return self.icon_families.variant(icons, self.custom_scheme_builder.is_dark(scheme)) if icons else ""

    def gtk_custom(self, chosen: str) -> CustomScheme | None:
        """A custom GTK scheme is Adwaita in its light or dark form with the scheme's colors laid over it."""
        return self.custom_schemes.find(chosen) if self.custom_schemes.is_custom(chosen) else None

    def qt_scheme(self, chosen: str) -> str:
        if self.kde_color_schemes.find(chosen) is not None:
            return chosen
        return "BreezeDark" if "dark" in chosen.lower() else "BreezeLight"

    def kvantum_theme(self, scheme: str) -> str:
        if not self.kvantum_themes.style_installed():
            return ""
        return scheme if scheme in self.kvantum_themes.available() else ""

    def qt_platform_theme(self) -> str:
        # Inside Plasma, Qt already uses the KDE platform theme without being told to.
        return "" if self.desktop.is_any("kde") else self.qt_platform_themes.recommended()
