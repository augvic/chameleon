from dataclasses import dataclass

from ..custom_scheme import CustomScheme


@dataclass(frozen=True)
class ColorSchemeEntry:
    """One color scheme as the user picks it, for the whole desktop. Its four colors (in a CustomScheme) dress GTK
    apps, its KDE scheme dresses Qt apps, and its background decides whether it counts as light or dark.

    kind is "adwaita" (GNOME's own light or dark), "kde" (an installed KDE scheme), "kvantum" (a KDE scheme that
    comes with a Kvantum theme) or "custom" (one the user designed)."""

    identifier: str
    name: str
    kind: str
    colors: CustomScheme
    kde_name: str
    dark: bool

    @property
    def is_custom(self) -> bool:
        return self.kind == "custom"
