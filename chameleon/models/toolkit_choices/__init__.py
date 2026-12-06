from dataclasses import dataclass


@dataclass(frozen=True)
class ToolkitChoices:
    """Everything Chameleon decides on the user's behalf from the two light/dark choices."""

    gtk_theme: str
    gtk_dark: bool
    desktop_color_scheme: str
    qt_dark: bool
    qt_style: str
    qt_platform_theme: str
    kde_color_scheme: str
    kvantum_theme: str
