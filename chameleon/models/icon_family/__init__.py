from dataclasses import dataclass


@dataclass(frozen=True)
class IconFamily:
    """One icon theme as the user sees it, with the installed variant to use under a light and a dark color scheme.
    Themes without variants are a family of one, whose light and dark variants are the theme itself."""

    name: str
    light: str
    dark: str
    members: tuple[str, ...]

    def variant(self, dark: bool) -> str:
        return self.dark if dark else self.light
