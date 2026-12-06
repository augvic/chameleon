import os

from ...models import Desktop

ALIASES: dict[str, str] = {
    "ubuntu": "gnome",
    "pop": "gnome",
    "plasma": "kde",
    "x-cinnamon": "cinnamon",
    "unity": "gnome",
}


class DesktopDetector:
    def __init__(self, environment: dict[str, str] | None = None) -> None:
        self.environment = dict(os.environ) if environment is None else environment

    def detect(self) -> Desktop:
        identifiers = self.declared_identifiers()
        if self.environment.get("HYPRLAND_INSTANCE_SIGNATURE") and "hyprland" not in identifiers:
            identifiers.append("hyprland")
        if self.environment.get("KDE_FULL_SESSION") and "kde" not in identifiers:
            identifiers.append("kde")
        if self.environment.get("SWAYSOCK") and "sway" not in identifiers:
            identifiers.append("sway")
        return Desktop(tuple(identifiers), self.environment.get("XDG_SESSION_TYPE", "unknown"))

    def declared_identifiers(self) -> list[str]:
        raw = self.environment.get("XDG_CURRENT_DESKTOP", "") or self.environment.get("DESKTOP_SESSION", "")
        identifiers: list[str] = []
        for token in raw.replace(";", ":").split(":"):
            name = ALIASES.get(token.strip().lower(), token.strip().lower())
            if name and name not in identifiers:
                identifiers.append(name)
        return identifiers
