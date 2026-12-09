import re

from ...models import IconFamily
from ..icon_themes import IconThemes
from ..theme_directories import ThemeDirectories

TONED_NAME = re.compile(r"^(?P<base>.+?)[-_ ]?(?P<tone>dark|light)$", re.IGNORECASE)


class IconFamilies:
    """Groups the light and dark variants icon packs install side by side (Papirus, Papirus-Dark, Papirus-Light;
    breeze, breeze-dark) into one family, so the user picks a theme once and Chameleon uses the variant that suits
    each toolkit's color scheme. Variants are recognized by name: an explicit light or dark variant wins, and the
    plain theme covers the tone that has none."""

    def __init__(self, icon_themes: IconThemes, theme_directories: ThemeDirectories) -> None:
        self.icon_themes = icon_themes
        self.theme_directories = theme_directories
        self.stamp: tuple[tuple[str, float], ...] = ()
        self.cached: list[IconFamily] = []

    def available(self) -> list[IconFamily]:
        """Cached until a theme folder appears or disappears: the profile switcher asks for this on every switch."""
        stamp = self.directories_stamp()
        if stamp != self.stamp:
            self.stamp, self.cached = stamp, self.group([entry.name for entry in self.icon_themes.available()])
        return self.cached

    def find(self, name: str) -> IconFamily | None:
        """The family of a family name or of any of its variants, so profiles that name a variant still work."""
        folded = name.lower()
        return next((family for family in self.available() if family.name.lower() == folded or folded in (member.lower() for member in family.members)), None)

    def family_name(self, name: str) -> str:
        family = self.find(name)
        return family.name if family is not None else name

    def variant(self, name: str, dark: bool) -> str:
        family = self.find(name)
        return family.variant(dark) if family is not None else name

    def group(self, names: list[str]) -> list[IconFamily]:
        groups: dict[str, dict[str, str]] = {}
        bases: dict[str, str] = {}
        for name in names:
            match = TONED_NAME.match(name)
            base, tone = (match.group("base"), match.group("tone").lower()) if match else (name, "plain")
            key = base.lower()
            groups.setdefault(key, {})[tone] = name
            bases.setdefault(key, base)
        families = [self.family(bases[key], members) for key, members in groups.items()]
        return sorted(families, key=lambda family: family.name.lower())

    def family(self, base: str, members: dict[str, str]) -> IconFamily:
        if len(members) == 1:
            only = next(iter(members.values()))
            return IconFamily(only, only, only, (only,))
        plain = members.get("plain")
        light = members.get("light") or plain or members["dark"]
        dark = members.get("dark") or plain or members["light"]
        return IconFamily(plain or base, light, dark, tuple(sorted(members.values(), key=str.lower)))

    def directories_stamp(self) -> tuple[tuple[str, float], ...]:
        stamps: list[tuple[str, float]] = []
        for root in self.theme_directories.icon_roots():
            try:
                stamps.append((str(root), root.stat().st_mtime))
            except OSError:
                continue
        return tuple(stamps)
