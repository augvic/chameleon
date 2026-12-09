from chameleon.configuration import Configuration
from chameleon.models import Appearance

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build


def test_window_border_colors_reach_hyprland_s_own_borders(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.window_borders.focused = ["#33ccff", "#00ff99ee"]
    appearance.window_borders.unfocused = ["#595959"]
    assert not actions.apply_appearance.execute(appearance).failures
    conf = (configuration.config_home / "hypr" / "chameleon.conf").read_text()
    assert "general:col.active_border = rgba(33ccffff) rgba(00ff99ee) 45deg" in conf
    assert "general:col.inactive_border = rgba(595959ff)" in conf
    # Set at once too, without waiting for Hyprland to reload its configuration.
    assert ["hyprctl", "keyword", "general:col.active_border", "rgba(33ccffff) rgba(00ff99ee) 45deg"] in command_runner.calls
    # With no colors, Hyprland keeps its own.
    appearance.window_borders.focused, appearance.window_borders.unfocused = [], []
    assert not actions.apply_appearance.execute(appearance).failures
    assert "col." not in (configuration.config_home / "hypr" / "chameleon.conf").read_text()
