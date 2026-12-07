from pathlib import Path

import pytest

from chameleon.configuration import Configuration
from chameleon.models import CommandResult


class FakeCommandRunner:
    def __init__(self, programs: set[str] | None = None) -> None:
        self.programs = programs or set()
        self.calls: list[list[str]] = []
        self.gsettings_values: dict[str, str] = {}

    def exists(self, program: str) -> bool:
        return program in self.programs

    def run(
        self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None
    ) -> CommandResult:
        self.calls.append(arguments)
        if arguments[:2] == ["gsettings", "list-keys"]:
            return CommandResult(0, "gtk-theme icon-theme cursor-theme cursor-size font-name color-scheme accent-color picture-uri picture-uri-dark picture-options custom-keybindings name command binding", "")
        if arguments[:2] == ["gsettings", "get"]:
            return CommandResult(0, self.gsettings_values.get(f"{arguments[2]}/{arguments[3]}", "''") + "\n", "")
        if arguments[:2] == ["gsettings", "set"]:
            self.gsettings_values[f"{arguments[2]}/{arguments[3]}"] = arguments[4]
        return CommandResult(0, "", "")

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        self.calls.append(arguments)


@pytest.fixture
def configuration(tmp_path: Path) -> Configuration:
    home = tmp_path / "home"
    home.mkdir()
    share = tmp_path / "usr-share"
    share.mkdir()
    created = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(share), "XDG_CURRENT_DESKTOP": "Hyprland", "CHAMELEON_SYSTEM_ROOT": str(tmp_path / "root")})
    created.ensure_directories()
    return created


@pytest.fixture
def command_runner() -> FakeCommandRunner:
    return FakeCommandRunner({"gsettings"})
