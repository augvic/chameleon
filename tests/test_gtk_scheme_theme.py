from chameleon.configuration import Configuration
from chameleon.environment import IniEditor
from chameleon.models import Appearance

from .conftest import FakeCommandRunner
from .test_apply_and_restore import INTERFACE, build, write_breeze_schemes


def install_adw_gtk3(configuration: Configuration) -> None:
    for name in ("adw-gtk3", "adw-gtk3-dark"):
        for toolkit in ("gtk-3.0", "gtk-4.0"):
            folder = configuration.data_dirs[0] / "themes" / name / toolkit
            folder.mkdir(parents=True)
            (folder / "gtk.css").write_text(f"/* {name} {toolkit} */\n")


def gtk_theme(runner: FakeCommandRunner) -> str:
    return runner.gsettings_values[f"{INTERFACE}/gtk-theme"].strip("'")


def test_with_adw_gtk3_gtk_apps_wear_the_scheme_through_a_theme_named_after_it(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    install_adw_gtk3(configuration)
    write_breeze_schemes(configuration)
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeDark"
    assert not actions.apply_appearance.execute(appearance).failures
    first = gtk_theme(command_runner)
    assert first.startswith("Chameleon-GTK-")
    theme = configuration.data_home / "themes" / first
    gtk3 = (theme / "gtk-3.0" / "gtk.css").read_text()
    assert gtk3.startswith(f'@import url("file://{configuration.data_dirs[0]}/themes/adw-gtk3-dark/gtk-3.0/gtk.css");')
    assert "@define-color window_bg_color #202326;" in gtk3 and "@define-color accent_bg_color #3584e4;" in gtk3
    assert "--window-bg-color: #202326;" in (theme / "gtk-4.0" / "gtk.css").read_text()
    assert IniEditor().read(configuration.config_home / "gtk-3.0" / "settings.ini")["Settings"]["gtk-theme-name"] == first
    # gtk.css outranks the theme and is read once: colors there would hold open apps to this scheme.
    user_css = (configuration.config_home / "gtk-3.0" / "gtk.css").read_text()
    assert "chameleon-scheme: BreezeDark" in user_css and "@define-color" not in user_css
    # Another accent is another theme, so open apps restyle; the one before is no longer needed.
    appearance.colors.accent = "#e01b24"
    assert not actions.apply_appearance.execute(appearance).failures
    second = gtk_theme(command_runner)
    assert second.startswith("Chameleon-GTK-") and second != first
    assert not theme.exists()
    appearance.themes.color_scheme = "adwaita:light"
    assert not actions.apply_appearance.execute(appearance).failures
    assert "adw-gtk3/gtk-3.0" in (configuration.data_home / "themes" / gtk_theme(command_runner) / "gtk-3.0" / "gtk.css").read_text()


def test_without_adw_gtk3_gtk_keeps_adwaita(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    write_breeze_schemes(configuration)
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeDark"
    assert not build(configuration, command_runner).apply_appearance.execute(appearance).failures
    assert gtk_theme(command_runner) == "Adwaita-dark"
    assert not (configuration.data_home / "themes").exists() or not any((configuration.data_home / "themes").glob("Chameleon-GTK-*"))
