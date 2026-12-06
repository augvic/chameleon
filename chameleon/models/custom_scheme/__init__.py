from dataclasses import dataclass


@dataclass(frozen=True)
class CustomScheme:
    """A color scheme the user designed once for both GTK and Qt. The accent color stays global."""

    name: str
    slug: str
    background: str
    surface: str
    header: str
    text: str

    @property
    def identifier(self) -> str:
        return f"custom:{self.slug}"

    @property
    def kde_name(self) -> str:
        return f"Custom-{self.slug}"
