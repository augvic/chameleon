import json
from pathlib import Path

from ...environment import ExtensionSettings
from ...models import Appearance, CustomScheme, ToolkitChoices
from ...palette import ColorMath
from .variant_dictionary import VariantDictionary

SCHEMA = "org.gnome.shell.extensions.blur-my-shell"
AUTO_MODE = "pipeline-auto-mode"
PIPELINE_KEYS = ("pipeline-light", "pipeline-dark")
PIPELINE = "pipeline_chameleon"
# Pipelines earlier Chameleon versions added; taken out so the list holds only what is in use.
RETIRED_PIPELINES = ("pipeline_chameleon_light",)
# The blur, then the scheme's background laid over it at 80%: the result has the scheme's tone and stays close to
# its brightness whatever the wallpaper, so the text Blur my Shell picks for the light or dark style stays readable.
TINT = 0.8
FALLBACK_BACKGROUND = {False: "#fafafb", True: "#222226"}
# (component, key choosing its text style, value of that key meaning "follow the system style").
STYLED_COMPONENTS: tuple[tuple[str, str, int], ...] = (
    ("overview", "style-components", 4),
    ("appfolder", "style-dialogs", 4),
    ("panel", "style-panel", 4),
    ("dash-to-dock", "style-dash-to-dock", 3),
    ("popup", "style-popup", 3),
)

APPLICATIONS = "applications"
# Blur my Shell's blur behind app windows, set for a translucent scheme: on for every app (opaque ones show nothing of
# it), the windows themselves left fully opaque, since the scheme's own backgrounds are what lets the desktop show.
APPLICATION_KEYS = ("blur", "enable-all", "opacity", "dynamic-opacity", "customize", "sigma", "brightness")
# Blur my Shell's blur strength (sigma) at the scheme's strongest blur; 50 gives its own default, 30.
STRONGEST_SIGMA = 60


class BlurMyShell:
    """Dresses the Blur my Shell extension in the color scheme and keeps it readable. A component whose text style
    follows the system turns its text dark in a light style and light in a dark one, so its blurred background must
    follow too: Chameleon gives those components a pipeline tinted with the scheme's background, whose brightness the
    wallpaper can barely move. Components given a fixed style are left as they are."""

    key = "blur_my_shell"
    label = "Blur my Shell"
    description = "Tints the blur behind the overview, panel, dock, folders and popups with the color scheme, so their text stays readable."

    def __init__(self, blur_settings: ExtensionSettings, variant_dictionary: VariantDictionary, color_math: ColorMath, saved_application_blur: Path) -> None:
        self.blur_settings = blur_settings
        # What the user had set for app windows before a translucent scheme took them over, to give back after.
        self.saved_application_blur = saved_application_blur
        self.variant_dictionary = variant_dictionary
        self.color_math = color_math

    def is_available(self) -> bool:
        return self.blur_settings.is_available()

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        snapshot: dict[str, str] = {}
        for component, _style_key, _automatic in STYLED_COMPONENTS:
            for key in (AUTO_MODE, *PIPELINE_KEYS):
                value = self.blur_settings.get(key, f"{SCHEMA}.{component}")
                if value is not None:
                    snapshot[f"{component}/{key}"] = value
        for key in APPLICATION_KEYS:
            value = self.blur_settings.get(key, f"{SCHEMA}.{APPLICATIONS}")
            if value is not None:
                snapshot[f"{APPLICATIONS}/{key}"] = value
        return snapshot

    def restore_settings(self, values: dict[str, str]) -> None:
        for compound, value in values.items():
            component, _, key = compound.rpartition("/")
            if not component:
                # Backups made before the light pipeline existed only kept the auto mode, under the component's name.
                component, key = compound, AUTO_MODE
            if any(component == known for known, _style_key, _automatic in STYLED_COMPONENTS) and key in (AUTO_MODE, *PIPELINE_KEYS):
                self.blur_settings.set_raw(key, value, f"{SCHEMA}.{component}")
            elif component == APPLICATIONS and key in APPLICATION_KEYS:
                self.blur_settings.set_raw(key, value, f"{SCHEMA}.{APPLICATIONS}")

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.blur_applications(toolkits.palette)
        following = [component for component, style_key, automatic in STYLED_COMPONENTS if self.follows_system(component, style_key, automatic)]
        background = toolkits.palette.background if toolkits.palette is not None else FALLBACK_BACKGROUND[toolkits.gtk_dark]
        if not following or not self.register_pipeline(background):
            return
        for component in following:
            schema = f"{SCHEMA}.{component}"
            for key in PIPELINE_KEYS:
                self.blur_settings.set_string(key, PIPELINE, schema)
            self.blur_settings.set_raw(AUTO_MODE, "true", schema)

    def blur_applications(self, palette: CustomScheme | None) -> None:
        """Blurs the desktop behind app windows while the scheme is translucent and asks for blur; otherwise gives
        back what the user had, if a translucent scheme had taken it over."""
        schema = f"{SCHEMA}.{APPLICATIONS}"
        if palette is not None and palette.translucent and palette.blur > 0:
            if not self.saved_application_blur.is_file():
                saved = {key: value for key in APPLICATION_KEYS if (value := self.blur_settings.get(key, schema)) is not None}
                self.saved_application_blur.parent.mkdir(parents=True, exist_ok=True)
                self.saved_application_blur.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
            sigma = max(1, round(palette.blur * STRONGEST_SIGMA / 100))
            for key, value in (("blur", "true"), ("enable-all", "true"), ("opacity", "255"), ("dynamic-opacity", "false"), ("customize", "true"),
                               ("sigma", str(sigma)), ("brightness", "1.0")):
                self.blur_settings.set_raw(key, value, schema)
            return
        if not self.saved_application_blur.is_file():
            return
        try:
            saved = json.loads(self.saved_application_blur.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved = {}
        for key, value in saved.items() if isinstance(saved, dict) else []:
            if key in APPLICATION_KEYS and isinstance(value, str):
                self.blur_settings.set_raw(key, value, schema)
        self.saved_application_blur.unlink(missing_ok=True)

    def follows_system(self, component: str, style_key: str, automatic: int) -> bool:
        style = (self.blur_settings.get(style_key, f"{SCHEMA}.{component}") or "").split()[-1:]
        return style == [str(automatic)]

    def pipeline(self, background: str) -> str:
        red, green, blue = (round(channel / 255, 4) for channel in self.color_math.to_rgb(background))
        return (
            "{'name': <'Chameleon (color scheme)'>, 'effects': <["
            "<{'type': <'dual_kawase_blur'>, 'id': <'effect_chameleon_blur'>, 'params': <{'unscaled_radius': <30>, 'brightness': <1.0>}>}>, "
            f"<{{'type': <'color'>, 'id': <'effect_chameleon_tint'>, 'params': <{{'color': <({red}, {green}, {blue}, {TINT})>, 'blend_mode': <0>}}>}}>"
            "]>}"
        )

    def register_pipeline(self, background: str) -> bool:
        entries = self.variant_dictionary.entries(self.blur_settings.get("pipelines") or "")
        if entries is None:
            return False
        wanted = self.pipeline(background)
        retired = [name for name in RETIRED_PIPELINES if name in entries]
        if entries.get(PIPELINE) == wanted and not retired:
            return True
        for name in retired:
            del entries[name]
        entries[PIPELINE] = wanted
        return self.blur_settings.set_raw("pipelines", self.variant_dictionary.render(entries))
