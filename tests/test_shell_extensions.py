from pathlib import Path

from chameleon.backends import BlurMyShell, TilingMyGnome
from chameleon.backends.blur_my_shell import LIGHT_PIPELINE, SCHEMA as BLUR_SCHEMA, STYLED_COMPONENTS
from chameleon.backends.blur_my_shell.variant_dictionary import VariantDictionary
from chameleon.configuration import Configuration
from chameleon.environment import ExtensionSettings
from chameleon.models import Appearance, CommandResult
from chameleon.palette import BorderGradient
from chameleon.serialization import AppearanceCodec
from chameleon.palette import ColorMath

SCHEMA = "org.gnome.shell.extensions.tiling-my-gnome"


class ExtensionRunner:
    """gsettings that only knows the extension schema when it is given the extension's schema folder."""

    def __init__(self) -> None:
        self.values = {"active-border": "'rgba(33ccffee) rgba(00ff99ee) 90deg'", "inactive-border": "'rgba(595959aa)'"}
        self.sets: list[list[str]] = []

    def exists(self, program: str) -> bool:
        return program == "gsettings"

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        if "--schemadir" not in arguments:
            return CommandResult(1, "", "No such schema")
        action, key = arguments[3], arguments[5]
        if action == "get":
            return CommandResult(0, self.values[key] + "\n", "")
        self.sets.append(arguments)
        self.values[key] = arguments[6]
        return CommandResult(0, "", "")

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        return None


def install_extension(configuration: Configuration) -> None:
    schemas = configuration.data_home / "gnome-shell" / "extensions" / "tiling-my-gnome@augvic" / "schemas"
    schemas.mkdir(parents=True)
    (schemas / "gschemas.compiled").write_bytes(b"")


def test_gradient_parses_hyprland_syntax() -> None:
    gradient = BorderGradient().parse("rgba(33ccffee) rgb(00ff99) #f00 0xff0000ff 30deg")
    assert gradient is not None
    assert gradient.colors == ["#33ccffee", "#00ff99", "#ff0000", "#0000ff"]
    assert gradient.angle == 30
    assert BorderGradient().parse("banana") is None


def test_gradient_formats_single_and_multiple_colors() -> None:
    gradient = BorderGradient()
    assert gradient.format(["#ff0000"], 45) == "rgba(ff0000ff)"
    assert gradient.format(["#ff0000", "#00ff0080"], 400) == "rgba(ff0000ff) rgba(00ff0080) 40deg"


def test_not_available_without_extension(configuration: Configuration) -> None:
    settings = ExtensionSettings(ExtensionRunner(), [configuration.data_home], "tiling-my-gnome@augvic", SCHEMA)
    assert not TilingMyGnome(settings, BorderGradient()).is_available()


def test_applies_colors_and_keeps_the_extension_angle(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    backend = TilingMyGnome(ExtensionSettings(runner, [configuration.data_home], "tiling-my-gnome@augvic", SCHEMA), BorderGradient())
    appearance = Appearance()
    appearance.window_borders.focused = ["#e66100", "#3584e4"]
    appearance.window_borders.unfocused = ["#59595980"]
    backend.apply(appearance, None)  # type: ignore[arg-type]
    assert runner.values["active-border"] == "'rgba(e66100ff) rgba(3584e4ff) 90deg'"
    assert runner.values["inactive-border"] == "'rgba(59595980)'"


def test_empty_colors_leave_the_extension_alone(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    TilingMyGnome(ExtensionSettings(runner, [configuration.data_home], "tiling-my-gnome@augvic", SCHEMA), BorderGradient()).apply(Appearance(), None)  # type: ignore[arg-type]
    assert runner.sets == []


def test_snapshot_round_trip(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    backend = TilingMyGnome(ExtensionSettings(runner, [configuration.data_home], "tiling-my-gnome@augvic", SCHEMA), BorderGradient())
    snapshot = backend.snapshot_settings()
    runner.values["active-border"] = "'rgba(000000ff)'"
    backend.restore_settings(snapshot)
    assert runner.values["active-border"] == "'rgba(33ccffee) rgba(00ff99ee) 90deg'"


def test_profiles_keep_border_colors() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance()
    appearance.window_borders.focused = ["#ff0000", "#00ff0080"]
    assert codec.loads(codec.dumps(appearance)) == appearance


class BlurRunner:
    """gsettings for Blur my Shell installed for the user, with each component's style and auto mode."""

    def __init__(self, styles: dict[str, int]) -> None:
        self.values: dict[tuple[str, str], str] = {}
        for component, style_key, _automatic in STYLED_COMPONENTS:
            self.values[(f"{BLUR_SCHEMA}.{component}", style_key)] = str(styles.get(component, 0))
            self.values[(f"{BLUR_SCHEMA}.{component}", "pipeline-auto-mode")] = "false"
            self.values[(f"{BLUR_SCHEMA}.{component}", "pipeline-light")] = "'pipeline_default_light'"
        self.values[(BLUR_SCHEMA, "pipelines")] = "{'pipeline_default': {'name': <'Default'>, 'effects': <[<{'type': <'blur'>}>]>}, 'it\\'s': {'name': <'a, b'>}}"

    def exists(self, program: str) -> bool:
        return program == "gsettings"

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        if "--schemadir" not in arguments:
            return CommandResult(1, "", "No such schema")
        action, schema, key = arguments[3], arguments[4], arguments[5]
        if action == "get":
            return CommandResult(0, self.values.get((schema, key), "") + "\n", "")
        self.values[(schema, key)] = arguments[6]
        return CommandResult(0, "", "")

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        return None


def install_blur(configuration: Configuration) -> None:
    schemas = configuration.data_home / "gnome-shell" / "extensions" / "blur-my-shell@aunetx" / "schemas"
    schemas.mkdir(parents=True)
    (schemas / "gschemas.compiled").write_bytes(b"")


def test_blur_background_follows_the_style_only_where_text_does(configuration: Configuration) -> None:
    install_blur(configuration)
    runner = BlurRunner({"overview": 4, "dash-to-dock": 3, "panel": 2})
    backend = BlurMyShell(ExtensionSettings(runner, [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary())
    snapshot = backend.snapshot_settings()
    backend.apply(Appearance(), None)  # type: ignore[arg-type]
    auto = {component: runner.values[(f"{BLUR_SCHEMA}.{component}", "pipeline-auto-mode")] for component, _key, _value in STYLED_COMPONENTS}
    assert auto == {"overview": "true", "appfolder": "false", "panel": "false", "dash-to-dock": "true", "popup": "false"}
    assert runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-light")] == f"'{LIGHT_PIPELINE}'"
    assert runner.values[(f"{BLUR_SCHEMA}.panel", "pipeline-light")] == "'pipeline_default_light'"
    pipelines = VariantDictionary().entries(runner.values[(BLUR_SCHEMA, "pipelines")])
    assert pipelines is not None and list(pipelines) == ["pipeline_default", "it's", LIGHT_PIPELINE]
    assert pipelines["pipeline_default"] == "{'name': <'Default'>, 'effects': <[<{'type': <'blur'>}>]>}"
    backend.restore_settings(snapshot)
    assert runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-auto-mode")] == "false"
    assert runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-light")] == "'pipeline_default_light'"


def test_blur_restores_backups_made_before_the_light_pipeline(configuration: Configuration) -> None:
    install_blur(configuration)
    runner = BlurRunner({"overview": 4})
    runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-auto-mode")] = "true"
    backend = BlurMyShell(ExtensionSettings(runner, [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary())
    backend.restore_settings({"overview": "false"})
    assert runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-auto-mode")] == "false"


def test_blur_not_available_without_the_extension(configuration: Configuration) -> None:
    assert not BlurMyShell(ExtensionSettings(BlurRunner({}), [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary()).is_available()

