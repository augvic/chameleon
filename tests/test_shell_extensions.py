from pathlib import Path

from chameleon.backends import BlurMyShell, GnomeShellTheme, TilingMyGnome
from chameleon.backends.gnome_shell_theme import THEME_PREFIX, USER_THEME_UUID
from chameleon.backends.blur_my_shell import PIPELINE as LIGHT_PIPELINE, SCHEMA as BLUR_SCHEMA, STYLED_COMPONENTS
from chameleon.palette import ColorMath
from chameleon.backends.blur_my_shell.variant_dictionary import VariantDictionary
from chameleon.configuration import Configuration
from chameleon.environment import ExtensionSettings, GSettings
from chameleon.models import Appearance, CommandResult, CustomScheme, ToolkitChoices

from .conftest import FakeCommandRunner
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
    backend = BlurMyShell(ExtensionSettings(runner, [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary(), ColorMath(), configuration.application_data / "application-blur.json")
    snapshot = backend.snapshot_settings()
    backend.apply(Appearance(), light_and_dark()[0])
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
    backend = BlurMyShell(ExtensionSettings(runner, [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary(), ColorMath(), configuration.application_data / "application-blur.json")
    backend.restore_settings({"overview": "false"})
    assert runner.values[(f"{BLUR_SCHEMA}.overview", "pipeline-auto-mode")] == "false"


def test_blur_not_available_without_the_extension(configuration: Configuration) -> None:
    assert not BlurMyShell(ExtensionSettings(BlurRunner({}), [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary(), ColorMath(), configuration.application_data / "application-blur.json").is_available()


class ShellRunner(FakeCommandRunner):
    """gsettings with the User Themes schema installed globally and GNOME Shell's extension lists."""

    def __init__(self) -> None:
        super().__init__({"gsettings"})
        self.gsettings_values["org.gnome.shell.extensions.user-theme/name"] = "''"
        self.gsettings_values["org.gnome.shell/enabled-extensions"] = "['dash-to-dock@micxgx.gmail.com']"
        self.gsettings_values["org.gnome.shell/disabled-extensions"] = f"['{USER_THEME_UUID}', 'other@x']"

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        if arguments[:2] == ["gsettings", "list-keys"]:
            return CommandResult(0, "name enabled-extensions disabled-extensions", "")
        return super().run(arguments, extra_environment, timeout, input_text)


def shell_theme(configuration: Configuration, runner: ShellRunner) -> GnomeShellTheme:
    settings = ExtensionSettings(runner, [configuration.data_home], USER_THEME_UUID, "org.gnome.shell.extensions.user-theme")
    return GnomeShellTheme(configuration, settings, GSettings(runner), ColorMath())


def light_and_dark() -> tuple[ToolkitChoices, ToolkitChoices]:
    common = {"gtk_theme": "Adwaita", "qt_dark": False, "qt_style": "Breeze", "qt_platform_theme": "kde", "kde_color_scheme": "BreezeLight", "kvantum_theme": ""}
    light = CustomScheme("Paper", "paper", "#f4efe6", "#fffaf2", "#e8dfd0", "#2b2620")
    dark = CustomScheme("Midnight", "midnight", "#10202a", "#162c38", "#0b1820", "#e6f2f5")
    return (
        ToolkitChoices(gtk_dark=False, desktop_color_scheme="prefer-light", palette=light, **common),  # type: ignore[arg-type]
        ToolkitChoices(gtk_dark=True, desktop_color_scheme="prefer-dark", palette=dark, **common),  # type: ignore[arg-type]
    )


def user_theme(runner: ShellRunner) -> str:
    return runner.gsettings_values["org.gnome.shell.extensions.user-theme/name"].strip("'")


def test_the_shell_wears_the_color_scheme_in_both_styles(configuration: Configuration) -> None:
    runner = ShellRunner()
    backend = shell_theme(configuration, runner)
    light, dark = light_and_dark()
    snapshot = backend.snapshot_settings()
    backend.apply(Appearance(), light)
    light_name = user_theme(runner)
    assert light_name.startswith(THEME_PREFIX)
    text = (configuration.data_home / "themes" / light_name / "gnome-shell" / "gnome-shell.css").read_text()
    assert text.startswith('@import url("resource:///org/gnome/shell/theme/gnome-shell-light.css");')
    assert "#overviewGroup {\n  background-color: #f4efe6; }" in text and "#dash .dash-background {\n  background-color: #fffaf2; }" in text
    assert "@" not in text.split("\n", 1)[1].replace("@import", "")
    assert USER_THEME_UUID in runner.gsettings_values["org.gnome.shell/enabled-extensions"]
    assert runner.gsettings_values["org.gnome.shell/disabled-extensions"] == "['other@x']"
    backend.apply(Appearance(), dark)
    dark_name = user_theme(runner)
    assert dark_name.startswith(THEME_PREFIX) and dark_name != light_name
    text = (configuration.data_home / "themes" / dark_name / "gnome-shell" / "gnome-shell.css").read_text()
    assert "gnome-shell-dark.css" in text and "#overviewGroup {\n  background-color: #10202a; }" in text and "st-lighten(" in text
    # The theme it replaced is gone; User Themes already loaded the new one.
    assert not (configuration.data_home / "themes" / light_name).exists()
    backend.restore_settings(snapshot)
    assert user_theme(runner) == ""


def test_a_shell_theme_the_user_chose_is_kept(configuration: Configuration) -> None:
    runner = ShellRunner()
    runner.gsettings_values["org.gnome.shell.extensions.user-theme/name"] = "'Orchis'"
    backend = shell_theme(configuration, runner)
    light, dark = light_and_dark()
    backend.apply(Appearance(), light)
    backend.apply(Appearance(), dark)
    assert user_theme(runner) == "Orchis"
    assert not (configuration.data_home / "themes").exists()


def test_the_theme_of_an_earlier_version_is_replaced(configuration: Configuration) -> None:
    runner = ShellRunner()
    runner.gsettings_values["org.gnome.shell.extensions.user-theme/name"] = "'Chameleon-Light'"
    retired = configuration.data_home / "themes" / "Chameleon-Light" / "gnome-shell"
    retired.mkdir(parents=True)
    (retired / "gnome-shell.css").write_text("old")
    shell_theme(configuration, runner).apply(Appearance(), light_and_dark()[1])
    assert user_theme(runner).startswith(THEME_PREFIX)
    assert not retired.parent.exists()
