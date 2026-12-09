from dataclasses import dataclass


@dataclass(frozen=True)
class CustomScheme:
    """A color scheme the user designed once for both GTK and Qt. The accent color stays global. opacity is how much
    of the windows' backgrounds is drawn, in percent (100 is opaque; text always stays solid), and blur how strongly
    the desktop seen through them is blurred, from 0 to 100."""

    name: str
    slug: str
    background: str
    surface: str
    header: str
    text: str
    opacity: int = 100
    blur: int = 0

    @property
    def translucent(self) -> bool:
        return self.opacity < 100

    @property
    def alpha(self) -> float:
        return self.opacity / 100

    @property
    def identifier(self) -> str:
        return f"custom:{self.slug}"

    @property
    def kde_name(self) -> str:
        return f"Custom-{self.slug}"
