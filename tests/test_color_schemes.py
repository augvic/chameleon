import pytest

from chameleon.catalog import KvantumThemes
from chameleon.configuration import Configuration

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build, make_catalog


def install_kde_scheme(configuration: Configuration, name: str, text: str) -> None:
    schemes = configuration.data_dirs[0] / "color-schemes"
    schemes.mkdir(parents=True, exist_ok=True)
    (schemes / f"{name}.colors").write_text(text)


def test_one_list_holds_gnome_custom_kde_and_kvantum_schemes(configuration: Configuration, command_runner: FakeCommandRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    install_kde_scheme(configuration, "Nordic", "[Colors:Window]\nBackgroundNormal=46,52,64\nForegroundNormal=216,222,233\n[Colors:View]\nBackgroundNormal=59,66,82\n")
    install_kde_scheme(configuration, "KvLight", "[Colors:Window]\nBackgroundNormal=240,240,240\nForegroundNormal=20,20,20\n")
    (configuration.data_dirs[0] / "Kvantum" / "KvLight").mkdir(parents=True)
    (configuration.data_dirs[0] / "Kvantum" / "KvLight" / "KvLight.kvconfig").write_text("[%General]\n")
    monkeypatch.setattr(KvantumThemes, "style_installed", lambda self: True)
    build(configuration, command_runner).save_custom_scheme.execute("Paper", background="#f4efe6", surface="#fffaf2", header="#e8dfd0", text="#2b2620")
    entries = make_catalog(configuration, command_runner).color_schemes.available()
    summary = [(entry.identifier, entry.kind, entry.dark) for entry in entries]
    assert summary == [
        ("adwaita:light", "adwaita", False),
        ("adwaita:dark", "adwaita", True),
        ("custom:paper", "custom", False),
        ("KvLight", "kvantum", False),
        ("Nordic", "kde", True),
    ]
    nordic = entries[-1].colors
    # A scheme without a Header group shows its window color in header bars.
    assert (nordic.background, nordic.surface, nordic.header, nordic.text) == ("#2e3440", "#3b4252", "#2e3440", "#d8dee9")


@pytest.mark.parametrize(("identifier", "expected"), [("adwaita:dark", "adwaita:dark"), ("GoneDark", "adwaita:dark"), ("Gone", "adwaita:light"), ("custom:gone", "adwaita:light")])
def test_a_scheme_that_is_not_installed_falls_back_on_adwaita(configuration: Configuration, command_runner: FakeCommandRunner, identifier: str, expected: str) -> None:
    assert make_catalog(configuration, command_runner).color_schemes.find(identifier).identifier == expected


def test_a_custom_schemes_kde_file_leads_to_the_custom_scheme(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    build(configuration, command_runner).save_custom_scheme.execute("Midnight", background="#10202a", surface="#162c38", header="#0b1820", text="#e6f2f5")
    entry = make_catalog(configuration, command_runner).color_schemes.find("Custom-midnight")
    assert (entry.identifier, entry.kind, entry.dark, entry.kde_name) == ("custom:midnight", "custom", True, "Custom-midnight")
