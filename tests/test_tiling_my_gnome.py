from pathlib import Path

from chameleon.backends import TilingMyGnome
from chameleon.configuration import Configuration
from chameleon.environment import TilingSettings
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
    settings = TilingSettings(ExtensionRunner(), [configuration.data_home])
    assert not TilingMyGnome(settings, BorderGradient()).is_available()


def test_applies_colors_and_keeps_the_extension_angle(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    backend = TilingMyGnome(TilingSettings(runner, [configuration.data_home]), BorderGradient())
    appearance = Appearance()
    appearance.window_borders.focused = ["#e66100", "#3584e4"]
    appearance.window_borders.unfocused = ["#59595980"]
    backend.apply(appearance, None)  # type: ignore[arg-type]
    assert runner.values["active-border"] == "'rgba(e66100ff) rgba(3584e4ff) 90deg'"
    assert runner.values["inactive-border"] == "'rgba(59595980)'"


def test_empty_colors_leave_the_extension_alone(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    TilingMyGnome(TilingSettings(runner, [configuration.data_home]), BorderGradient()).apply(Appearance(), None)  # type: ignore[arg-type]
    assert runner.sets == []


def test_snapshot_round_trip(configuration: Configuration) -> None:
    install_extension(configuration)
    runner = ExtensionRunner()
    backend = TilingMyGnome(TilingSettings(runner, [configuration.data_home]), BorderGradient())
    snapshot = backend.snapshot_settings()
    runner.values["active-border"] = "'rgba(000000ff)'"
    backend.restore_settings(snapshot)
    assert runner.values["active-border"] == "'rgba(33ccffee) rgba(00ff99ee) 90deg'"


def test_profiles_keep_border_colors() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance()
    appearance.window_borders.focused = ["#ff0000", "#00ff0080"]
    assert codec.loads(codec.dumps(appearance)) == appearance
