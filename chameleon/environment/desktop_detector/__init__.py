import os

from ...models import Desktop

# Sessions built on GNOME that name themselves differently.
ALIASES: dict[str, str] = {"ubuntu": "gnome", "pop": "gnome", "unity": "gnome"}


class DesktopDetector:
    """The running session's desktop names, from XDG_CURRENT_DESKTOP: Chameleon runs on GNOME only."""

    def __init__(self, environment: dict[str, str] | None = None) -> None:
        self.environment = dict(os.environ) if environment is None else environment

    def detect(self) -> Desktop:
        return Desktop(tuple(self.declared_identifiers()), self.environment.get("XDG_SESSION_TYPE", "unknown"))

    def declared_identifiers(self) -> list[str]:
        raw = self.environment.get("XDG_CURRENT_DESKTOP", "") or self.environment.get("DESKTOP_SESSION", "")
        identifiers: list[str] = []
        for token in raw.replace(";", ":").split(":"):
            name = ALIASES.get(token.strip().lower(), token.strip().lower())
            if name and name not in identifiers:
                identifiers.append(name)
        return identifiers
