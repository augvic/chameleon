from pathlib import Path

import pytest

from chameleon.actions.register_switch_shortcut import ShortcutNotation
from chameleon.configuration import Configuration
from chameleon.errors import SafeError
from chameleon.models import QuickSwitch
from chameleon.preferences import Preferences

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build

BINDING_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/chameleon-switcher/"


def test_shortcut_notation_for_every_desktop() -> None:
    notation = ShortcutNotation()
    chord = notation.parse("Meta+Alt+P")
    assert notation.gnome(chord) == "<Super><Alt>p"
    assert notation.hyprland(chord) == "SUPER ALT, P"
    assert notation.sway(chord) == "Mod4+Mod1+p"
    assert notation.plasma(chord) == "Meta+Alt+P"
    with pytest.raises(SafeError):
        notation.parse("P")
    with pytest.raises(SafeError):
        notation.parse("Ctrl+Alt")


def test_shortcut_is_registered_in_gnome_and_hyprland(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    hyprland = configuration.config_home / "hypr" / "hyprland.conf"
    hyprland.parent.mkdir(parents=True)
    hyprland.write_text("monitor = ,preferred,auto,1\n")
    action = build(configuration, command_runner).register_switch_shortcut
    registered = action.execute(QuickSwitch(True, "Ctrl+Shift+F9"))
    assert registered == ["GNOME", "Hyprland"]
    values = command_runner.gsettings_values
    assert values[f"{BINDING_SCHEMA}/binding"] == "'<Control><Shift>f9'"
    assert "--switch-profile" in values[f"{BINDING_SCHEMA}/command"]
    assert "chameleon-switcher" in values["org.gnome.settings-daemon.plugins.media-keys/custom-keybindings"]
    shortcuts = (configuration.config_home / "hypr" / "chameleon-shortcuts.conf").read_text()
    assert "bind = CTRL SHIFT, F9, exec," in shortcuts and "--switch-profile" in shortcuts
    assert "chameleon-shortcuts.conf" in hyprland.read_text()

    action.execute(QuickSwitch(False, "Ctrl+Shift+F9"))
    assert "chameleon-switcher" not in values["org.gnome.settings-daemon.plugins.media-keys/custom-keybindings"]
    assert "chameleon-shortcuts.conf" not in hyprland.read_text()
    assert Preferences(configuration).quick_switch() == QuickSwitch(False, "Ctrl+Shift+F9")


def test_shortcut_is_only_re_registered_when_needed(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    action = build(configuration, command_runner).register_switch_shortcut
    action.ensure()
    first = len(command_runner.calls)
    action.ensure()
    assert len(command_runner.calls) == first


def test_preferences_remember_the_current_profile(configuration: Configuration) -> None:
    preferences = Preferences(configuration)
    assert preferences.current_profile() == ""
    preferences.set_current_profile(Path("/profiles/night.json"))
    assert Preferences(configuration).current_profile() == "/profiles/night.json"
    assert preferences.quick_switch() == QuickSwitch()


def test_shortcut_reaches_the_resident_switcher_through_dbus(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    command_runner.programs.add("gdbus")
    action = build(configuration, command_runner).register_switch_shortcut
    action.execute(QuickSwitch(True, "Meta+Alt+P"))
    command = command_runner.gsettings_values[f"{BINDING_SCHEMA}/command"]
    assert "gdbus call --session --dest io.github.chameleon.Switcher" in command and "--switch-profile" in command
    activation = (configuration.data_home / "dbus-1" / "services" / "io.github.chameleon.Switcher.service").read_text()
    assert "Name=io.github.chameleon.Switcher" in activation and "--switcher-daemon" in activation
    autostart = configuration.config_home / "autostart" / "io.github.chameleon.switcher.desktop"
    assert "--switcher-daemon" in autostart.read_text()
    action.execute(QuickSwitch(False, "Meta+Alt+P"))
    assert not autostart.exists()
