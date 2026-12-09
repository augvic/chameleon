from dataclasses import dataclass

from ..custom_scheme import CustomScheme


@dataclass(frozen=True)
class ToolkitChoices:
    """Everything Chameleon decides on the user's behalf from the GTK and Qt color scheme choices."""

    gtk_theme: str
    gtk_dark: bool
    desktop_color_scheme: str
    qt_dark: bool
    qt_style: str
    qt_platform_theme: str
    kde_color_scheme: str
    kvantum_theme: str
    gtk_custom: CustomScheme | None = None
    # The scheme the profile names, and its four colors, for targets that dress the desktop itself in them.
    color_scheme: str = ""
    palette: CustomScheme | None = None
    # The icon theme variant each toolkit uses: the light or dark one of the chosen family, to suit its scheme.
    gtk_icon_theme: str = ""
    qt_icon_theme: str = ""
    # A GTK theme Chameleon generates for the scheme (adw-gtk3 with its colors), when adw-gtk3 is installed.
    gtk_scheme_theme: str = ""
    gtk_scheme_base: str = ""

    @property
    def live_gtk_theme(self) -> str:
        """The theme name for settings that open apps watch (GSettings, XSettings). GTK 3 apps only restyle live
        when the theme name changes; the prefer-dark flag and gtk.css are read once, at start."""
        if self.gtk_scheme_theme:
            return self.gtk_scheme_theme
        return f"{self.gtk_theme}-dark" if self.gtk_dark and self.gtk_theme == "Adwaita" else self.gtk_theme
