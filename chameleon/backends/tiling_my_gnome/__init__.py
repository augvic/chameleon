from pathlib import Path

from ...environment import ExtensionSettings
from ...models import Appearance, ToolkitChoices
from ...palette import BorderGradient
from ...palette.border_gradient import DEFAULT_ANGLE

BORDER_KEYS: tuple[str, ...] = ("active-border", "inactive-border")


class TilingMyGnome:
    key = "tiling_my_gnome"
    label = "Tiling My Gnome"
    description = "Window border colors of the Tiling My Gnome extension (active-border and inactive-border)."

    def __init__(self, tiling_settings: ExtensionSettings, border_gradient: BorderGradient) -> None:
        self.tiling_settings = tiling_settings
        self.border_gradient = border_gradient

    def is_available(self) -> bool:
        return self.tiling_settings.is_available()

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        snapshot: dict[str, str] = {}
        for key in BORDER_KEYS:
            value = self.tiling_settings.get(key)
            if value is not None:
                snapshot[key] = value
        return snapshot

    def restore_settings(self, values: dict[str, str]) -> None:
        for key in BORDER_KEYS:
            if key in values:
                self.tiling_settings.set_raw(key, values[key])

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        borders = appearance.window_borders
        self.apply_border("active-border", borders.focused)
        self.apply_border("inactive-border", borders.unfocused)

    def apply_border(self, key: str, colors: list[str]) -> None:
        """The gradient angle is not part of a profile: the extension's own angle is kept (it usually rotates it)."""
        if not colors:
            return
        current = self.border_gradient.parse(self.tiling_settings.get_string(key) or "")
        angle = current.angle if current is not None else DEFAULT_ANGLE
        self.tiling_settings.set_string(key, self.border_gradient.format(colors, angle))
