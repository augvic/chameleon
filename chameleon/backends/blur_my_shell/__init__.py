from pathlib import Path

from ...environment import ExtensionSettings
from ...models import Appearance, ToolkitChoices
from .variant_dictionary import VariantDictionary

SCHEMA = "org.gnome.shell.extensions.blur-my-shell"
AUTO_MODE = "pipeline-auto-mode"
LIGHT_PIPELINE_KEY = "pipeline-light"
LIGHT_PIPELINE = "pipeline_chameleon_light"
# Blur, then white laid over it at 70%: the background ends at least 70% bright whatever the wallpaper, so the dark
# text Blur my Shell uses in the light style stays readable. Its own light pipeline barely lightens dark wallpapers.
LIGHT_PIPELINE_VALUE = (
    "{'name': <'Chameleon (light style)'>, 'effects': <["
    "<{'type': <'dual_kawase_blur'>, 'id': <'effect_chameleon_light_blur'>, 'params': <{'unscaled_radius': <30>, 'brightness': <1.0>}>}>, "
    "<{'type': <'color'>, 'id': <'effect_chameleon_light_color'>, 'params': <{'color': <(1.0, 1.0, 1.0, 0.7)>, 'blend_mode': <0>}>}>"
    "]>}"
)
# (component, key choosing its text style, value of that key meaning "follow the system style").
STYLED_COMPONENTS: tuple[tuple[str, str, int], ...] = (
    ("overview", "style-components", 4),
    ("appfolder", "style-dialogs", 4),
    ("panel", "style-panel", 4),
    ("dash-to-dock", "style-dash-to-dock", 3),
    ("popup", "style-popup", 3),
)


class BlurMyShell:
    """Keeps the Blur my Shell extension readable in light and dark styles. A component whose text style follows the
    system turns its text dark in a light style, so its blurred background must turn light with it: Chameleon makes
    the background follow the style and gives the light style a pipeline that is light on any wallpaper. Components
    given a fixed style are left as they are."""

    key = "blur_my_shell"
    label = "Blur my Shell"
    description = "Makes the blur behind the overview, panel, dock, folders and popups follow the light or dark style, like their text."

    def __init__(self, blur_settings: ExtensionSettings, variant_dictionary: VariantDictionary) -> None:
        self.blur_settings = blur_settings
        self.variant_dictionary = variant_dictionary

    def is_available(self) -> bool:
        return self.blur_settings.is_available()

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        snapshot: dict[str, str] = {}
        for component, _style_key, _automatic in STYLED_COMPONENTS:
            for key in (AUTO_MODE, LIGHT_PIPELINE_KEY):
                value = self.blur_settings.get(key, f"{SCHEMA}.{component}")
                if value is not None:
                    snapshot[f"{component}/{key}"] = value
        return snapshot

    def restore_settings(self, values: dict[str, str]) -> None:
        for compound, value in values.items():
            component, _, key = compound.rpartition("/")
            if not component:
                # Backups made before the light pipeline existed only kept the auto mode, under the component's name.
                component, key = compound, AUTO_MODE
            if any(component == known for known, _style_key, _automatic in STYLED_COMPONENTS) and key in (AUTO_MODE, LIGHT_PIPELINE_KEY):
                self.blur_settings.set_raw(key, value, f"{SCHEMA}.{component}")

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        following = [component for component, style_key, automatic in STYLED_COMPONENTS if self.follows_system(component, style_key, automatic)]
        if not following or not self.register_light_pipeline():
            return
        for component in following:
            schema = f"{SCHEMA}.{component}"
            self.blur_settings.set_string(LIGHT_PIPELINE_KEY, LIGHT_PIPELINE, schema)
            self.blur_settings.set_raw(AUTO_MODE, "true", schema)

    def follows_system(self, component: str, style_key: str, automatic: int) -> bool:
        style = (self.blur_settings.get(style_key, f"{SCHEMA}.{component}") or "").split()[-1:]
        return style == [str(automatic)]

    def register_light_pipeline(self) -> bool:
        entries = self.variant_dictionary.entries(self.blur_settings.get("pipelines") or "")
        if entries is None:
            return False
        if entries.get(LIGHT_PIPELINE) == LIGHT_PIPELINE_VALUE:
            return True
        entries[LIGHT_PIPELINE] = LIGHT_PIPELINE_VALUE
        return self.blur_settings.set_raw("pipelines", self.variant_dictionary.render(entries))
