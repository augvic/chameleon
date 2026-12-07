from dataclasses import dataclass

from ....errors import SafeError

MODIFIERS = ("Meta", "Ctrl", "Alt", "Shift")


@dataclass(frozen=True)
class Chord:
    modifiers: tuple[str, ...]
    key: str


class ShortcutNotation:
    """Translates Qt's portable shortcut notation ("Meta+Alt+P") into each desktop's own."""

    def parse(self, shortcut: str) -> Chord:
        parts = [part.strip() for part in shortcut.split("+") if part.strip()]
        if not parts or parts[-1] in MODIFIERS:
            raise SafeError("Choose a shortcut that ends with a regular key, for example Super+Alt+P.")
        modifiers = tuple(part for part in parts[:-1] if part in MODIFIERS)
        if not modifiers:
            raise SafeError("Use at least one modifier (Super, Ctrl, Alt or Shift) so the shortcut doesn't steal a normal key.")
        return Chord(modifiers, parts[-1])

    def gnome(self, chord: Chord) -> str:
        names = {"Meta": "<Super>", "Ctrl": "<Control>", "Alt": "<Alt>", "Shift": "<Shift>"}
        return "".join(names[modifier] for modifier in chord.modifiers) + chord.key.lower()

    def hyprland(self, chord: Chord) -> str:
        names = {"Meta": "SUPER", "Ctrl": "CTRL", "Alt": "ALT", "Shift": "SHIFT"}
        return " ".join(names[modifier] for modifier in chord.modifiers) + f", {chord.key.upper()}"

    def sway(self, chord: Chord) -> str:
        names = {"Meta": "Mod4", "Ctrl": "Ctrl", "Alt": "Mod1", "Shift": "Shift"}
        return "+".join([*(names[modifier] for modifier in chord.modifiers), chord.key.lower()])

    def plasma(self, chord: Chord) -> str:
        return "+".join([*chord.modifiers, chord.key.upper()])
