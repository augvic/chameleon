import ast
import hashlib
import shutil
from pathlib import Path

from ...configuration import Configuration
from ...environment import ExtensionSettings, GSettings
from ...models import Appearance, CustomScheme, ToolkitChoices
from ...palette import ColorMath

THEME_PREFIX = "Chameleon-Shell-"
# Names earlier versions used; still recognized as Chameleon's own, and removed once replaced.
RETIRED_THEMES = ("Chameleon-Light",)
USER_THEME_UUID = "user-theme@gnome-shell-extensions.gcampax.github.com"
SHELL = "org.gnome.shell"
TEMPLATE = Path(__file__).with_name("overview.css.in")
GNOME_STYLESHEET = "resource:///org/gnome/shell/theme/gnome-shell-{style}.css"
# GNOME's own overview colors, for schemes Chameleon cannot read colors from.
FALLBACK = {
    False: CustomScheme("Adwaita Light", "adwaita-light", "#ebebed", "#fafafb", "#ebebed", "#222226"),
    True: CustomScheme("Adwaita Dark", "adwaita-dark", "#222226", "#38383b", "#2e2e32", "#fafafb"),
}


class GnomeShellTheme:
    """Dresses GNOME Shell in the color scheme. GNOME's light style only lightens the top bar and menus, and both
    styles keep the overview, app grid, folders, search and dash in GNOME's own dark gray. Chameleon gives the shell a
    theme, through the User Themes extension: GNOME's own light or dark stylesheet, with those parts in the scheme's
    colors. Each theme is named after its contents, because User Themes only reloads when the name changes. A shell
    theme the user chose themselves is never replaced."""

    key = "gnome_shell_theme"
    label = "GNOME Shell overview and dash"
    description = "The overview, app grid, folders, search and dash in the color scheme's colors, through the User Themes extension."

    def __init__(self, configuration: Configuration, user_theme_settings: ExtensionSettings, gsettings: GSettings, color_math: ColorMath) -> None:
        self.themes = configuration.data_home / "themes"
        self.user_theme_settings = user_theme_settings
        self.gsettings = gsettings
        self.color_math = color_math

    def is_available(self) -> bool:
        return self.user_theme_settings.is_available()

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        value = self.user_theme_settings.get("name")
        return {"name": value} if value is not None else {}

    def restore_settings(self, values: dict[str, str]) -> None:
        if "name" in values:
            self.user_theme_settings.set_raw("name", values["name"])

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        current = self.user_theme_settings.get_string("name") or ""
        if current and not self.is_own(current):
            return
        stylesheet = self.stylesheet(toolkits.palette or FALLBACK[toolkits.gtk_dark], toolkits.gtk_dark)
        name = THEME_PREFIX + hashlib.sha256(stylesheet.encode("utf-8")).hexdigest()[:10]
        target = self.themes / name / "gnome-shell" / "gnome-shell.css"
        if not target.is_file() or target.read_text(encoding="utf-8", errors="replace") != stylesheet:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(stylesheet, encoding="utf-8")
        self.enable_user_themes()
        self.user_theme_settings.set_string("name", name)
        self.remove_old_themes(keep=name)

    def is_own(self, name: str) -> bool:
        return name.startswith(THEME_PREFIX) or name in RETIRED_THEMES

    def stylesheet(self, scheme: CustomScheme, dark: bool) -> str:
        math = self.color_math
        background, text = scheme.background, scheme.text
        # The dash and search results sit on the overview: they need to stand apart from it even when a scheme's
        # surface is its background.
        surface = scheme.surface if abs(math.luminance(scheme.surface) - math.luminance(background)) > 0.02 else math.mix(background, text, 0.08)
        values = {
            "@OVERVIEW@": background,
            "@SURFACE@": surface,
            "@ENTRY@": math.mix(surface, text, 0.08),
            "@ENTRY_HOVER@": math.mix(surface, text, 0.14),
            "@ENTRY_DISABLED@": math.mix(background, text, 0.04),
            "@THUMBNAIL@": math.mix(background, text, 0.15),
            "@DIM@": math.mix(text, background, 0.35),
            "@INK@": text,
            "@INK_RGB@": self.rgb(text),
            "@SURFACE_RGB@": self.rgb(surface),
            "@OVERVIEW_RGB@": self.rgb(background),
            "@SHADE@": "st-lighten" if dark else "st-darken",
        }
        body = TEMPLATE.read_text(encoding="utf-8")
        for placeholder, value in values.items():
            body = body.replace(placeholder, value)
        base = GNOME_STYLESHEET.format(style="dark" if dark else "light")
        return f'@import url("{base}");\n\n{body}'

    def rgb(self, color: str) -> str:
        return ", ".join(str(channel) for channel in self.color_math.to_rgb(color))

    def remove_old_themes(self, keep: str) -> None:
        if not self.themes.is_dir():
            return
        for folder in self.themes.iterdir():
            if folder.name != keep and self.is_own(folder.name) and (folder / "gnome-shell").is_dir():
                shutil.rmtree(folder, ignore_errors=True)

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
