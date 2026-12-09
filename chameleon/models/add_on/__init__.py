from dataclasses import dataclass


@dataclass(frozen=True)
class AddOn:
    """Something Chameleon does more with, and can install: a distribution package ("package"), a GNOME Shell
    extension from extensions.gnome.org ("extension") or one released on GitHub ("release"). key names the package
    in Chameleon's own terms, or is the extension's UUID."""

    key: str
    name: str
    purpose: str
    kind: str
