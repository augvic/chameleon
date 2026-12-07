from pathlib import Path

from ....environment import GSettings

FIT_OPTIONS: dict[str, str] = {"zoom": "zoom", "scaled": "scaled", "stretched": "stretched", "centered": "centered", "wallpaper": "wallpaper", "spanned": "spanned"}
SNAPSHOT_KEYS: tuple[tuple[str, str], ...] = (
    ("org.gnome.desktop.background", "picture-uri"),
    ("org.gnome.desktop.background", "picture-uri-dark"),
    ("org.gnome.desktop.background", "picture-options"),
    ("org.gnome.desktop.screensaver", "picture-uri"),
    ("org.gnome.desktop.screensaver", "picture-options"),
    ("org.cinnamon.desktop.background", "picture-uri"),
    ("org.cinnamon.desktop.background", "picture-options"),
    ("org.mate.background", "picture-filename"),
    ("org.mate.background", "picture-options"),
)


class GnomeWallpaper:
    """GNOME and its relatives (Cinnamon, MATE) keep the wallpaper in GSettings; schemas that are not installed are skipped."""

    def __init__(self, gsettings: GSettings) -> None:
        self.gsettings = gsettings

    def snapshot(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for schema, key in SNAPSHOT_KEYS:
            value = self.gsettings.get(schema, key)
            if value is not None:
                values[f"{schema}/{key}"] = value
        return values

    def restore(self, values: dict[str, str]) -> None:
        for compound, value in values.items():
            schema, _, key = compound.rpartition("/")
            self.gsettings.set_raw(schema, key, value)

    def apply(self, desktop: Path, lock_screen: Path, fit: str) -> None:
        option = FIT_OPTIONS.get(fit, "zoom")
        # One transaction per schema: GNOME Shell reloads and cross-fades the background on every change it sees.
        self.gsettings.set_together(
            "org.gnome.desktop.background",
            "/org/gnome/desktop/background/",
            {"picture-uri": desktop.as_uri(), "picture-uri-dark": desktop.as_uri(), "picture-options": option},
        )
        self.gsettings.set_together(
            "org.gnome.desktop.screensaver", "/org/gnome/desktop/screensaver/", {"picture-uri": lock_screen.as_uri(), "picture-options": option}
        )
        self.gsettings.set_string("org.cinnamon.desktop.background", "picture-uri", desktop.as_uri())
        self.gsettings.set_string("org.cinnamon.desktop.background", "picture-options", option)
        self.gsettings.set_string("org.mate.background", "picture-filename", str(desktop))
        self.gsettings.set_string("org.mate.background", "picture-options", option)
