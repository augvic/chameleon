import ast
from pathlib import Path

from ...configuration import Configuration
from ...environment import ExtensionSettings, GSettings
from ...models import Appearance, ToolkitChoices

THEME_NAME = "Chameleon-Light"
USER_THEME_UUID = "user-theme@gnome-shell-extensions.gcampax.github.com"
SHELL = "org.gnome.shell"
OVERRIDES = Path(__file__).with_name("light-overview.css")
LIGHT_STYLESHEET = 'resource:///org/gnome/shell/theme/gnome-shell-light.css'


class GnomeShellTheme:
    """GNOME's light style only lightens the top bar and menus: the overview, app grid and dash stay dark. In the
    light style Chameleon gives the shell a theme, through the User Themes extension, that is GNOME's own light
    stylesheet with those parts recolored light; in the dark style it goes back to GNOME's own theme. A shell theme
    the user chose themselves is never replaced."""

    key = "gnome_shell_theme"
    label = "GNOME Shell overview and dash"
    description = "A light overview, app grid and dash in the light style, through the User Themes extension."

    def __init__(self, configuration: Configuration, user_theme_settings: ExtensionSettings, gsettings: GSettings) -> None:
        self.stylesheet = configuration.data_home / "themes" / THEME_NAME / "gnome-shell" / "gnome-shell.css"
        self.user_theme_settings = user_theme_settings
        self.gsettings = gsettings

    def is_available(self) -> bool:
        return self.user_theme_settings.is_available()

    def managed_files(self) -> list[Path]:
        return [self.stylesheet]

    def snapshot_settings(self) -> dict[str, str]:
        value = self.user_theme_settings.get("name")
        return {"name": value} if value is not None else {}

    def restore_settings(self, values: dict[str, str]) -> None:
        if "name" in values:
            self.user_theme_settings.set_raw("name", values["name"])

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        current = self.user_theme_settings.get_string("name") or ""
        if current not in ("", THEME_NAME):
            return
        if toolkits.gtk_dark:
            self.user_theme_settings.set_string("name", "")
            return
        changed = self.write_stylesheet()
        self.enable_user_themes()
        if changed and current == THEME_NAME:
            # User Themes only reloads when the name changes, so a stylesheet updated in place needs a nudge.
            self.user_theme_settings.set_string("name", "")
        self.user_theme_settings.set_string("name", THEME_NAME)

    def write_stylesheet(self) -> bool:
        text = f'@import url("{LIGHT_STYLESHEET}");\n\n' + OVERRIDES.read_text(encoding="utf-8")
        if self.stylesheet.is_file() and self.stylesheet.read_text(encoding="utf-8", errors="replace") == text:
            return False
        self.stylesheet.parent.mkdir(parents=True, exist_ok=True)
        self.stylesheet.write_text(text, encoding="utf-8")
        return True

    def enable_user_themes(self) -> None:
        enabled = self.extension_list("enabled-extensions")
        if enabled is not None and USER_THEME_UUID not in enabled:
            self.gsettings.set_raw(SHELL, "enabled-extensions", self.render([*enabled, USER_THEME_UUID]))
        disabled = self.extension_list("disabled-extensions")
        if disabled is not None and USER_THEME_UUID in disabled:
            self.gsettings.set_raw(SHELL, "disabled-extensions", self.render([uuid for uuid in disabled if uuid != USER_THEME_UUID]))

    def extension_list(self, key: str) -> list[str] | None:
        raw = (self.gsettings.get(SHELL, key) or "").removeprefix("@as").strip()
        try:
            value = ast.literal_eval(raw) if raw else None
        except (ValueError, SyntaxError):
            return None
        return [item for item in value if isinstance(item, str)] if isinstance(value, list) else None

    def render(self, items: list[str]) -> str:
        return "[" + ", ".join(self.gsettings.serialize_string(item) for item in items) + "]"
