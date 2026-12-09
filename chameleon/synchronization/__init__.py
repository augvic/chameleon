import copy

from ..catalog import ColorSchemes, IconFamilies, KvantumThemes, QtPlatformThemes, QtStyles
from ..models import Appearance, CustomScheme, Desktop, ToolkitChoices
from ..palette import CustomSchemeBuilder

GTK_THEME = "Adwaita"


class Synchronization:
    """Decides everything the user is not asked about, so every toolkit ends up coherent with the one color scheme
    chosen: the stock GTK theme in its light or dark form dressed in the scheme's colors, for Qt the scheme with the
    style and platform theme it needs (Kvantum's own style for Kvantum's schemes, Breeze otherwise), and the light or
    dark variant of the chosen icon theme, so icons always stand out from the background they are drawn on."""

    def __init__(
        self,
        desktop: Desktop,
        qt_styles: QtStyles,
        qt_platform_themes: QtPlatformThemes,
        kvantum_themes: KvantumThemes,
        color_schemes: ColorSchemes,
        custom_scheme_builder: CustomSchemeBuilder,
        icon_families: IconFamilies,
    ) -> None:
        self.desktop = desktop
        self.qt_styles = qt_styles
        self.qt_platform_themes = qt_platform_themes
        self.kvantum_themes = kvantum_themes
        self.color_schemes = color_schemes
        self.custom_scheme_builder = custom_scheme_builder
        self.icon_families = icon_families

    def resolve(self, appearance: Appearance, effective_icon_theme: str | None = None) -> Appearance:
        resolved = copy.deepcopy(appearance)
        if effective_icon_theme:
            resolved.icons.theme = effective_icon_theme
        return resolved

    def toolkits(self, appearance: Appearance) -> ToolkitChoices:
        """One scheme dresses every toolkit: Qt gets its KDE scheme, GTK gets Adwaita in its light or dark form with
        the scheme's colors laid over it, and its background decides what counts as dark everywhere else."""
        scheme = self.color_schemes.find(appearance.themes.color_scheme)
        kvantum_theme = self.kvantum_theme(scheme.kde_name)
        icons = appearance.icons.theme
        return ToolkitChoices(
            gtk_theme=GTK_THEME,
            gtk_dark=scheme.dark,
            desktop_color_scheme="prefer-dark" if scheme.dark else "prefer-light",
            qt_dark=scheme.dark,
            qt_style="kvantum" if kvantum_theme else self.qt_styles.preferred(),
            qt_platform_theme=self.qt_platform_theme(),
            kde_color_scheme=scheme.kde_name,
            kvantum_theme=kvantum_theme,
            gtk_custom=None if scheme.kind == "adwaita" else scheme.colors,
            color_scheme=scheme.identifier,
            palette=scheme.colors,
            gtk_icon_theme=self.icon_families.variant(icons, scheme.dark) if icons else "",
            qt_icon_theme=self.icon_families.variant(icons, scheme.dark) if icons else "",
        )

    def custom_scheme_icon_theme(self, appearance: Appearance, scheme: CustomScheme) -> str:
        """The icon variant a custom scheme gets, for previews of a scheme still being edited."""
        icons = appearance.icons.theme
        return self.icon_families.variant(icons, self.custom_scheme_builder.is_dark(scheme)) if icons else ""

    def kvantum_theme(self, scheme: str) -> str:
        if not self.kvantum_themes.style_installed():
            return ""
        return scheme if scheme in self.kvantum_themes.available() else ""

    def qt_platform_theme(self) -> str:
        # Inside Plasma, Qt already uses the KDE platform theme without being told to.
        return "" if self.desktop.is_any("kde") else self.qt_platform_themes.recommended()
