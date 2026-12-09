from pathlib import Path

import pytest

from chameleon.actions.install_add_ons import InstallAddOns
from chameleon.catalog import Catalog
from chameleon.configuration import Configuration
from chameleon.environment import Environment, ExtensionInstaller, GSettings, PackageInstaller
from chameleon.models import AddOn, CommandResult
from chameleon.palette import ColorMath, CustomSchemeBuilder
from chameleon.preferences import Preferences
from chameleon.serialization import CustomSchemeCodec

from .conftest import FakeCommandRunner


class Runner(FakeCommandRunner):
    """Answers what each test sets for a program, by its first argument."""

    def __init__(self, programs: set[str], answers: dict[str, CommandResult] | None = None) -> None:
        super().__init__(programs)
        self.answers = answers or {}

    def run(self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None) -> CommandResult:
        for key, answer in self.answers.items():
            if key in arguments:
                self.calls.append(arguments)
                return answer
        return super().run(arguments, extra_environment, timeout, input_text)


def os_release(root: Path, text: str) -> None:
    (root / "etc").mkdir(parents=True, exist_ok=True)
    (root / "etc" / "os-release").write_text(text)


@pytest.mark.parametrize(
    ("text", "family", "kvantum"),
    [
        ('ID=arch\n', "arch", "kvantum"),
        ('ID=manjaro\nID_LIKE=arch\n', "arch", "kvantum"),
        ('ID=linuxmint\nID_LIKE="ubuntu debian"\n', "debian", "qt-style-kvantum"),
        ('ID=fedora\n', "fedora", "kvantum"),
        ('ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\n', "suse", "kvantum-qt6"),
        ('ID=nixos\n', "", ""),
    ],
)
def test_the_distribution_family_names_its_packages(tmp_path: Path, text: str, family: str, kvantum: str) -> None:
    os_release(tmp_path, text)
    installer = PackageInstaller(FakeCommandRunner(), tmp_path)
    assert installer.family() == family and installer.package("kvantum") == kvantum


def test_packages_install_at_once_through_pkexec_and_only_where_the_distribution_has_them(tmp_path: Path) -> None:
    os_release(tmp_path, "ID=ubuntu\nID_LIKE=debian\n")
    runner = FakeCommandRunner({"pkexec", "apt-get"})
    installer = PackageInstaller(runner, tmp_path)
    assert installer.can_install("kvantum") and not installer.can_install("adw-gtk3")
    installer.install(["kvantum", "qt6ct"])
    assert runner.calls[-1] == ["pkexec", "apt-get", "install", "-y", "qt-style-kvantum", "qt6ct"]
    assert not PackageInstaller(FakeCommandRunner({"apt-get"}), tmp_path).can_install("kvantum")


def test_only_missing_add_ons_are_offered(configuration: Configuration, monkeypatch: pytest.MonkeyPatch) -> None:
    os_release(configuration.system_root, "ID=arch\n")
    monkeypatch.setattr("chameleon.catalog.kvantum_themes.STYLE_PLUGINS", ())
    monkeypatch.setattr("chameleon.catalog.qt_platform_themes.PLUGIN_DIRECTORIES", ())
    monkeypatch.setattr("chameleon.catalog.qt_styles.HOST_STYLE_PLUGIN_DIRECTORIES", ())
    runner = FakeCommandRunner({"pkexec", "pacman", "gsettings"})
    environment = Environment(configuration, runner)
    math = ColorMath()
    catalog = Catalog(configuration, environment, CustomSchemeCodec(math), math, CustomSchemeBuilder(math))
    # The fake gsettings answers for the GNOME extensions, so they count as installed; every package is missing.
    assert [add_on.key for add_on in catalog.add_ons.missing()] == ["kvantum", "adw-gtk3", "qt6ct", "breeze"]
    themes = configuration.data_dirs[0] / "themes" / "adw-gtk3" / "gtk-3.0"
    themes.mkdir(parents=True)
    (themes / "gtk.css").write_text("")
    catalog = Catalog(configuration, environment, CustomSchemeCodec(math), math, CustomSchemeBuilder(math))
    assert "adw-gtk3" not in [add_on.key for add_on in catalog.add_ons.missing()]


def test_declined_add_ons_are_remembered(configuration: Configuration) -> None:
    preferences = Preferences(configuration)
    preferences.decline_add_ons(["kvantum"])
    preferences.decline_add_ons(["breeze", "kvantum"])
    assert preferences.declined_add_ons() == {"kvantum", "breeze"}


def test_gnome_installs_extensions_from_its_site_after_asking(tmp_path: Path) -> None:
    runner = Runner({"gsettings"}, {"org.gnome.Shell.Extensions.InstallRemoteExtension": CommandResult(0, "('successful',)\n", "")})
    installer = ExtensionInstaller(runner, GSettings(runner), tmp_path)
    assert installer.install_remote("blur-my-shell@aunetx") == ""
    assert runner.calls[-1][-1] == "blur-my-shell@aunetx"
    runner.answers["org.gnome.Shell.Extensions.InstallRemoteExtension"] = CommandResult(0, "('cancelled',)\n", "")
    assert installer.install_remote("blur-my-shell@aunetx") == "Cancelled."


def test_a_released_extension_is_downloaded_installed_and_enabled(tmp_path: Path) -> None:
    runner = Runner({"curl", "gsettings"}, {"--fail": CommandResult(0, "", ""), "install": CommandResult(0, "", ""), "enable": CommandResult(1, "", "not loaded"),
                                           "list-keys": CommandResult(0, "enabled-extensions disabled-extensions", "")})
    runner.gsettings_values["org.gnome.shell/enabled-extensions"] = "['other@x']"
    installer = ExtensionInstaller(runner, GSettings(runner), tmp_path)
    assert installer.install_release("tiling-my-gnome@augvic", "https://example.invalid/x.zip") == ""
    assert ["gnome-extensions", "install", "--force", str(tmp_path / "tiling-my-gnome@augvic.shell-extension.zip")] in runner.calls
    assert "tiling-my-gnome@augvic" in runner.gsettings_values["org.gnome.shell/enabled-extensions"]
    runner.answers["--fail"] = CommandResult(22, "", "curl: (22) The requested URL returned error: 404")
    assert "404" in installer.install_release("tiling-my-gnome@augvic", "https://example.invalid/x.zip")


class FakePackages:
    def __init__(self, outcome: CommandResult) -> None:
        self.outcome = outcome
        self.installed: list[list[str]] = []

    def install(self, keys: list[str]) -> CommandResult:
        self.installed.append(keys)
        return self.outcome


class FakeExtensions:
    def install_remote(self, uuid: str) -> str:
        return "" if uuid.startswith("blur") else "Cancelled."

    def install_release(self, uuid: str, url: str) -> str:
        return ""


def test_each_add_on_gets_its_own_result_and_packages_ask_for_the_password_once() -> None:
    add_ons = [AddOn("kvantum", "Kvantum", "", "package"), AddOn("qt6ct", "qt6ct", "", "package"), AddOn("blur-my-shell@aunetx", "Blur my Shell", "", "extension"),
               AddOn("user-theme@gnome-shell-extensions.gcampax.github.com", "User Themes", "", "extension"), AddOn("tiling-my-gnome@augvic", "Tiling My GNOME", "", "release")]
    packages = FakePackages(CommandResult(126, "", "Error executing command as another user: Request dismissed"))
    results = InstallAddOns(packages, FakeExtensions()).execute(add_ons)  # type: ignore[arg-type]
    assert packages.installed == [["kvantum", "qt6ct"]]
    assert [(result.label, result.succeeded, result.message) for result in results] == [
        ("Kvantum", False, "The administrator password was not given."),
        ("qt6ct", False, "The administrator password was not given."),
        ("Blur my Shell", True, ""),
        ("User Themes", False, "Cancelled."),
        ("Tiling My GNOME", True, ""),
    ]
