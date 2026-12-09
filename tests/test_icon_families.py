from pathlib import Path

import pytest

from chameleon.catalog import IconFamilies, IconThemes, ThemeDirectories
from chameleon.configuration import Configuration
from chameleon.environment import IniEditor
from chameleon.models import Appearance

from .conftest import FakeCommandRunner
from .test_apply_and_restore import INTERFACE, build, write_breeze_schemes


def install_icon_themes(configuration: Configuration, *names: str) -> None:
    for name in names:
        theme = configuration.data_dirs[0] / "icons" / name
        (theme / "48x48" / "places").mkdir(parents=True)
        (theme / "index.theme").write_text(f"[Icon Theme]\nName={name}\nDirectories=48x48/places\n\n[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n")
        (theme / "48x48" / "places" / "folder.png").write_bytes(b"png")


def families(configuration: Configuration) -> IconFamilies:
    directories = ThemeDirectories(configuration)
    return IconFamilies(IconThemes(directories), directories)


def test_variants_are_listed_once_per_family(configuration: Configuration) -> None:
    install_icon_themes(configuration, "Papirus", "Papirus-Dark", "Papirus-Light", "breeze", "breeze-dark", "Adwaita", "Tela-blue-dark", "Tela-blue-light", "Lonely-dark")
    catalog = families(configuration)
    found = {family.name: (family.light, family.dark) for family in catalog.available()}
    assert found == {
        "Adwaita": ("Adwaita", "Adwaita"),
        "breeze": ("breeze", "breeze-dark"),
        "Lonely-dark": ("Lonely-dark", "Lonely-dark"),
        "Papirus": ("Papirus-Light", "Papirus-Dark"),
        "Tela-blue": ("Tela-blue-light", "Tela-blue-dark"),
    }
    # Profiles saved before families existed name a variant: it still leads to its family.
    assert catalog.family_name("Papirus-Dark") == "Papirus"
    assert catalog.variant("papirus-dark", dark=False) == "Papirus-Light"
    assert catalog.variant("Not-Installed", dark=True) == "Not-Installed"


def test_new_variants_are_noticed(configuration: Configuration) -> None:
    install_icon_themes(configuration, "breeze")
    catalog = families(configuration)
    assert catalog.variant("breeze", dark=True) == "breeze"
    install_icon_themes(configuration, "breeze-dark")
    assert catalog.variant("breeze", dark=True) == "breeze-dark"


@pytest.mark.parametrize(("scheme", "variant"), [("BreezeDark", "Papirus-Dark"), ("BreezeLight", "Papirus-Light"), ("adwaita:dark", "Papirus-Dark")])
def test_every_toolkit_gets_the_variant_for_the_scheme(configuration: Configuration, command_runner: FakeCommandRunner, scheme: str, variant: str) -> None:
    install_icon_themes(configuration, "Papirus", "Papirus-Dark", "Papirus-Light")
    write_breeze_schemes(configuration)
    appearance = Appearance()
    appearance.icons.theme = "Papirus"
    appearance.themes.color_scheme = scheme
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    assert command_runner.gsettings_values[f"{INTERFACE}/icon-theme"] == f"'{variant}'"
    assert f"gtk-icon-theme-name={variant}" in (configuration.config_home / "gtk-3.0" / "settings.ini").read_text()
    assert IniEditor().read(configuration.config_home / "kdeglobals")["Icons"]["Theme"] == variant
    assert IniEditor().read(configuration.config_home / "qt6ct" / "qt6ct.conf")["Appearance"]["icon_theme"] == variant


def test_capture_reports_the_family(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    install_icon_themes(configuration, "Papirus", "Papirus-Dark")
    settings = configuration.config_home / "gtk-3.0" / "settings.ini"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text("[Settings]\ngtk-icon-theme-name=Papirus-Dark\n")
    command_runner.gsettings_values[f"{INTERFACE}/icon-theme"] = "'Papirus-Dark'"
    assert build(configuration, command_runner).capture_appearance.execute().icons.theme == "Papirus"
