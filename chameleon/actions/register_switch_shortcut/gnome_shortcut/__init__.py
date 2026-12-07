import ast

from ....environment import GSettings

LIST_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
BINDING_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/chameleon-switcher/"
BINDING_SCHEMA = f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{BINDING_PATH}"


class GnomeShortcut:
    """A GNOME custom shortcut, the same kind Settings › Keyboard › Custom Shortcuts creates."""

    def __init__(self, gsettings: GSettings) -> None:
        self.gsettings = gsettings

    def register(self, binding: str, command: str) -> bool:
        if not self.gsettings.has_key(LIST_SCHEMA, "custom-keybindings"):
            return False
        self.gsettings.set_string(BINDING_SCHEMA, "name", "Chameleon profile switcher")
        self.gsettings.set_string(BINDING_SCHEMA, "command", command)
        self.gsettings.set_string(BINDING_SCHEMA, "binding", binding)
        paths = self.paths()
        if BINDING_PATH not in paths:
            self.save_paths([*paths, BINDING_PATH])
        return True

    def unregister(self) -> None:
        if self.gsettings.has_key(LIST_SCHEMA, "custom-keybindings"):
            self.save_paths([path for path in self.paths() if path != BINDING_PATH])

    def paths(self) -> list[str]:
        raw = (self.gsettings.get(LIST_SCHEMA, "custom-keybindings") or "[]").removeprefix("@as ")
        try:
            value = ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            return []
        return [path for path in value if isinstance(path, str)] if isinstance(value, list) else []

    def save_paths(self, paths: list[str]) -> None:
        self.gsettings.set_raw(LIST_SCHEMA, "custom-keybindings", "[" + ", ".join(f"'{path}'" for path in paths) + "]")
