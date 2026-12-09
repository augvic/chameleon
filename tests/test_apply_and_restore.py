from pathlib import Path

import pytest

from chameleon.actions import Actions
from chameleon.backends import Backends
from chameleon.catalog import Catalog, KvantumThemes
from chameleon.configuration import Configuration
from chameleon.environment import Environment, IniEditor
from chameleon.errors import SafeError
from chameleon.formatting import FontFormatter
from chameleon.models import Appearance
from chameleon.palette import ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer
from chameleon.preferences import Preferences
from chameleon.serialization import AppearanceCodec, CustomSchemeCodec
from chameleon.synchronization import Synchronization

from .conftest import FakeCommandRunner

INTERFACE = "org.gnome.desktop.interface"


def make_catalog(configuration: Configuration, runner: FakeCommandRunner) -> Catalog:
    return Catalog(configuration, Environment(configuration, runner), CustomSchemeCodec(ColorMath()), ColorMath(), CustomSchemeBuilder(ColorMath()))


def build(configuration: Configuration, runner: FakeCommandRunner) -> Actions:
    environment = Environment(configuration, runner)
    math = ColorMath()
    scheme_codec = CustomSchemeCodec(math)
    catalog = Catalog(configuration, environment, scheme_codec, math, CustomSchemeBuilder(math))
    formatter = FontFormatter()
    builder = QtPaletteBuilder(math)
    scheme_builder = CustomSchemeBuilder(math)
    synchronization = Synchronization(
        environment.desktop,
        catalog.qt_styles,
        catalog.qt_platform_themes,
        catalog.kvantum_themes,
        catalog.color_schemes,
        scheme_builder,
        catalog.icon_families,
        catalog.gtk_themes,
    )
    preferences = Preferences(configuration)
    backends = Backends(configuration, environment, catalog, formatter, math, builder, scheme_builder, preferences)
    return Actions(
        configuration, environment, catalog, backends, synchronization, AppearanceCodec(math), formatter, math, SvgRecolorer(math), scheme_codec, scheme_builder,
        preferences,
    )


def generated_scheme(configuration: Configuration, name: str = "") -> dict[str, dict[str, str]]:
    if not name:
        name = IniEditor().read(configuration.config_home / "kdeglobals")["General"]["ColorScheme"]
    return IniEditor().read(configuration.data_home / "color-schemes" / f"{name}.colors")


def active_icon_theme(configuration: Configuration, runner: FakeCommandRunner) -> Path:
    name = runner.gsettings_values[f"{INTERFACE}/icon-theme"].strip("'")
    return configuration.data_home / "icons" / name


def write_breeze_schemes(configuration: Configuration) -> None:
    schemes = configuration.data_dirs[0] / "color-schemes"
    schemes.mkdir(exist_ok=True)
    (schemes / "BreezeLight.colors").write_text("[Colors:Window]\nBackgroundNormal=239,240,241\nForegroundNormal=35,38,41\n")
    (schemes / "BreezeDark.colors").write_text(
        "[Colors:Window]\nBackgroundNormal=32,35,38\nForegroundNormal=252,252,252\n\n[Colors:View]\nBackgroundNormal=20,22,24\n"
    )


def test_apply_writes_toolkits_and_restore_original_undoes_it(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    gtk3_settings = configuration.config_home / "gtk-3.0" / "settings.ini"
    gtk3_settings.parent.mkdir(parents=True)
    gtk3_settings.write_text("[Settings]\ngtk-theme-name=Breeze\n")
    hyprland_conf = configuration.config_home / "hypr" / "hyprland.conf"
    hyprland_conf.parent.mkdir(parents=True)
    hyprland_conf.write_text("monitor = ,preferred,auto,1\n")
    actions = build(configuration, command_runner)

    appearance = Appearance(name="Test")
    appearance.themes.color_scheme = "adwaita:dark"
    appearance.cursors.theme = "Bibata"
    report = actions.apply_appearance.execute(appearance)

    assert not report.failures, report.failures
    settings = gtk3_settings.read_text()
    assert "gtk-theme-name=Adwaita" in settings and "gtk-application-prefer-dark-theme=1" in settings
    assert "gtk-application-prefer-dark-theme=1" in (configuration.config_home / "gtk-4.0" / "settings.ini").read_text()
    # Open GTK 3 apps only switch to dark live when the theme name changes.
    assert command_runner.gsettings_values[f"{INTERFACE}/gtk-theme"] == "'Adwaita-dark'"
    assert command_runner.gsettings_values[f"{INTERFACE}/color-scheme"] == "'prefer-dark'"
    assert "Inherits=Bibata" in (configuration.home / ".icons" / "default" / "index.theme").read_text()
    assert "source =" in hyprland_conf.read_text()
    qt6ct = configuration.config_home / "qt6ct"
    assert "active_colors=" in (qt6ct / "colors" / "Chameleon.conf").read_text()
    assert "custom_palette=true" in (qt6ct / "qt6ct.conf").read_text()

    actions.restore_backup.execute("original")
    assert gtk3_settings.read_text() == "[Settings]\ngtk-theme-name=Breeze\n"
    assert not (configuration.config_home / "gtk-4.0" / "gtk.css").exists()


def test_light_gtk_uses_default_desktop_scheme(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    appearance = Appearance()
    appearance.themes.color_scheme = "adwaita:light"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    assert "gtk-application-prefer-dark-theme=0" in (configuration.config_home / "gtk-3.0" / "settings.ini").read_text()
    assert command_runner.gsettings_values[f"{INTERFACE}/color-scheme"] == "'prefer-light'"


def test_folder_colors_build_a_derived_theme(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    theme = configuration.data_dirs[0] / "icons" / "Base"
    (theme / "48x48" / "places").mkdir(parents=True)
    (theme / "index.theme").write_text(
        "[Icon Theme]\nName=Base\nDirectories=48x48/places\n\n[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n"
    )
    (theme / "48x48" / "places" / "folder.svg").write_text('<svg><path fill="#5294e2"/></svg>')
    (theme / "48x48" / "places" / "folder-red.svg").write_text('<svg><path fill="#ff0000"/></svg>')
    actions = build(configuration, command_runner)

    appearance = Appearance()
    appearance.icons.theme = "Base"
    appearance.colors.accent = "#16a085"
    legacy = configuration.data_home / "icons" / configuration.derived_icon_theme_name
    legacy.mkdir(parents=True)
    (legacy / "index.theme").write_text("[Icon Theme]\nDirectories=48x48/places\nX-Chameleon-Base=Base\n")
    command_runner.gsettings_values[f"{INTERFACE}/icon-theme"] = f"'{legacy.name}'"
    assert actions.capture_appearance.execute().icons.theme == "Base"
    report = actions.apply_appearance.execute(appearance)

    derived = active_icon_theme(configuration, command_runner)
    assert derived.name.startswith(f"{configuration.derived_icon_theme_name}-")
    assert (derived / "48x48" / "places" / "folder.svg").read_text() == '<svg><path fill="#16a085"/></svg>'
    assert not (derived / "48x48" / "places" / "folder-red.svg").exists()
    assert "Inherits=Base,hicolor" in (derived / "index.theme").read_text()
    assert any(result.target == "folder_colors" and result.succeeded for result in report.results)
    assert actions.capture_appearance.execute().icons.theme == "Base"
    assert derived.name not in {entry.name for entry in make_catalog(configuration, command_runner).icon_themes.available()}
    assert (legacy / "index.theme").is_file()

    appearance.colors.accent = "#ff0000"
    switched = actions.apply_appearance.execute(appearance)
    new_theme = active_icon_theme(configuration, command_runner)
    assert new_theme != derived
    assert (new_theme / "48x48" / "places" / "folder.svg").read_text() == '<svg><path fill="#ff0000"/></svg>'
    assert (derived / "48x48" / "places" / "folder.svg").read_text() == '<svg><path fill="#16a085"/></svg>'
    actions.restore_backup.execute(switched.backup_identifier)
    assert active_icon_theme(configuration, command_runner) == derived


def test_folder_colors_ignore_parent_theme_layouts(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    share = configuration.data_dirs[0] / "icons"
    for name, directory, inherits in (("Child", "48x48/places", "Parent"), ("Parent", "places/64", "hicolor")):
        (share / name / directory).mkdir(parents=True)
        (share / name / "index.theme").write_text(
            f"[Icon Theme]\nName={name}\nInherits={inherits}\nDirectories={directory}\n\n[{directory}]\nSize=48\nContext=Places\nType=Fixed\n"
        )
        (share / name / directory / "folder.svg").write_text('<svg><path fill="#5294e2"/></svg>')
    appearance = Appearance()
    appearance.icons.theme = "Child"
    appearance.colors.accent = "#16a085"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    derived = active_icon_theme(configuration, command_runner)
    assert (derived / "48x48" / "places" / "folder.svg").exists()
    assert not (derived / "places").exists()


def test_qt_color_scheme_builds_a_complete_breeze_scheme_with_the_accent(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    write_breeze_schemes(configuration)
    kdeglobals = configuration.config_home / "kdeglobals"
    kdeglobals.parent.mkdir(parents=True, exist_ok=True)
    kdeglobals.write_text("[Icons]\nTheme=breeze\n\n[KDE]\nSingleClick=false\nAutomaticLookAndFeel=true\n")
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.icons.theme = "Papirus-Dark"
    appearance.colors.accent = "#16a085"
    applied_names = []
    for base, window in (("BreezeDark", "32,35,38"), ("BreezeLight", "239,240,241")):
        appearance.themes.color_scheme = base
        actions.apply_appearance.execute(appearance)
        scheme = generated_scheme(configuration)
        applied_names.append(scheme["General"]["Name"])
        assert scheme["General"]["X-Chameleon-Base"] == base
        assert scheme["Colors:Header"]["BackgroundNormal"] == window
        assert scheme["Colors:Header][Inactive"]["BackgroundNormal"] == window
        assert scheme["Colors:Selection"]["BackgroundNormal"] == "22,160,133"
    sections = IniEditor().read(kdeglobals)
    assert sections["KDE"]["AutomaticLookAndFeel"] == "false"
    assert len([call for call in command_runner.calls if "org.kde.kconfig.notify.ConfigChanged" in call]) == 1
    assert generated_scheme(configuration, applied_names[0])["General"]["X-Chameleon-Base"] == "BreezeDark"
    assert sections["General"]["ColorScheme"] == scheme["General"]["Name"]
    assert sections["General"]["ColorScheme"].startswith("Chameleon-")
    assert sections["Icons"]["Theme"] == "Papirus-Dark"
    assert sections["KDE"]["SingleClick"] == "false"
    assert not any(name.startswith("Chameleon") for name in make_catalog(configuration, command_runner).kde_color_schemes.available())
    actions.restore_backup.execute("original")
    assert IniEditor().read(kdeglobals)["KDE"]["AutomaticLookAndFeel"] == "true"


def test_a_kde_scheme_dresses_gtk_apps_too(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    write_breeze_schemes(configuration)
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeDark"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    # Its background is dark, so the whole desktop counts as dark.
    assert command_runner.gsettings_values[f"{INTERFACE}/color-scheme"] == "'prefer-dark'"
    assert generated_scheme(configuration)["General"]["X-Chameleon-Base"] == "BreezeDark"
    gtk3_css = (configuration.config_home / "gtk-3.0" / "gtk.css").read_text()
    assert "/* chameleon-scheme: BreezeDark */" in gtk3_css
    assert "@define-color theme_bg_color #202326;" in gtk3_css and "@define-color theme_base_color #141618;" in gtk3_css
    assert "--window-bg-color: #202326;" in (configuration.config_home / "gtk-4.0" / "gtk.css").read_text()
    assert build(configuration, command_runner).capture_appearance.execute().themes.color_scheme == "BreezeDark"


def test_every_target_is_written_without_creating_hyprland_conf(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    appearance = Appearance()
    appearance.cursors.theme = "Bibata"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    written = {result.target for result in report.results if result.succeeded}
    assert {"gtk2", "gtk3", "gtk4", "qt5ct", "qt6ct", "hyprland", "xsettings", "kde_applications", "fontconfig"} <= written
    hypr = configuration.config_home / "hypr"
    assert (hypr / "chameleon.conf").is_file()
    assert not (hypr / "hyprland.conf").exists()


def test_kvantum_scheme_switches_qt_to_the_matching_kvantum_theme(
    configuration: Configuration, command_runner: FakeCommandRunner, monkeypatch: pytest.MonkeyPatch
) -> None:
    share = configuration.data_dirs[0]
    (share / "color-schemes").mkdir()
    (share / "color-schemes" / "KvGnomeDark.colors").write_text("[Colors:Window]\nBackgroundNormal=30,30,30\n")
    (share / "Kvantum" / "KvGnomeDark").mkdir(parents=True)
    (share / "Kvantum" / "KvGnomeDark" / "KvGnomeDark.kvconfig").write_text("[%General]\n")
    monkeypatch.setattr(KvantumThemes, "style_installed", lambda self: True)
    appearance = Appearance()
    appearance.themes.color_scheme = "KvGnomeDark"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    assert "theme=KvGnomeDark" in (configuration.config_home / "Kvantum" / "kvantum.kvconfig").read_text()
    assert IniEditor().read(configuration.config_home / "kdeglobals")["KDE"]["widgetStyle"] == "kvantum"
    scheme = generated_scheme(configuration)
    assert scheme["General"]["X-Chameleon-Base"] == "KvGnomeDark"
    assert scheme["Colors:Header"]["BackgroundNormal"] == "30,30,30"
    assert "@define-color theme_bg_color #1e1e1e;" in (configuration.config_home / "gtk-3.0" / "gtk.css").read_text()


def test_portal_settings_always_follow_gtk_even_with_kde_dialogs(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    portals = configuration.data_dirs[0] / "xdg-desktop-portal" / "portals"
    portals.mkdir(parents=True)
    for name in ("gtk", "kde"):
        (portals / f"{name}.portal").write_text(
            f"[portal]\nDBusName=org.freedesktop.impl.portal.desktop.{name}\nInterfaces=org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.Settings;\n"
        )
    appearance = Appearance()
    appearance.portals.default = "kde"
    appearance.portals.interfaces["org.freedesktop.impl.portal.Settings"] = "kde"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    preferred = IniEditor().read(configuration.config_home / "xdg-desktop-portal" / "portals.conf")["preferred"]
    assert preferred["default"] == "kde"
    assert preferred["org.freedesktop.impl.portal.Settings"] == "gtk"


def test_plasma_applies_the_generated_scheme_to_the_whole_desktop(tmp_path: Path, command_runner: FakeCommandRunner) -> None:
    home = tmp_path / "plasma-home"
    home.mkdir()
    share = tmp_path / "plasma-share"
    (share / "color-schemes").mkdir(parents=True)
    (share / "color-schemes" / "BreezeLight.colors").write_text("[Colors:Window]\nBackgroundNormal=239,240,241\n")
    configuration = Configuration({"HOME": str(home), "XDG_DATA_DIRS": str(share), "XDG_CURRENT_DESKTOP": "KDE", "CHAMELEON_SYSTEM_ROOT": str(tmp_path / "root")})
    configuration.ensure_directories()
    configuration.config_home.mkdir(parents=True, exist_ok=True)
    (configuration.config_home / "plasmarc").write_text("[Theme]\nname=breeze-dark\n")
    command_runner.programs.add("kwriteconfig6")
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeLight"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    applied = [call for call in command_runner.calls if call[0] == "plasma-apply-colorscheme"]
    assert len(applied) == 1 and applied[0][1].startswith("Chameleon-")
    assert ["plasma-apply-desktoptheme", "default"] in command_runner.calls
    assert generated_scheme(configuration, applied[0][1])["General"]["X-Chameleon-Base"] == "BreezeLight"


def test_icon_theme_without_svg_folders_is_used_as_is(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    theme = configuration.data_dirs[0] / "icons" / "Pixels"
    (theme / "48x48" / "places").mkdir(parents=True)
    (theme / "index.theme").write_text("[Icon Theme]\nName=Pixels\nDirectories=48x48/places\n\n[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n")
    (theme / "48x48" / "places" / "folder.png").write_bytes(b"png")
    appearance = Appearance()
    appearance.icons.theme = "Pixels"
    report = build(configuration, command_runner).apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    assert command_runner.gsettings_values[f"{INTERFACE}/icon-theme"] == "'Pixels'"


def test_custom_accent_survives_a_restart(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.colors.accent = "#dbe612"
    actions.apply_appearance.execute(appearance)
    command_runner.gsettings_values[f"{INTERFACE}/accent-color"] = "'yellow'"
    assert actions.capture_appearance.execute().colors.accent == "#dbe612"


def test_kde_dialogs_are_restarted_to_pick_up_new_colors(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    write_breeze_schemes(configuration)
    build(configuration, command_runner).apply_appearance.execute(Appearance())
    assert ["systemctl", "--user", "--no-block", "try-restart", "plasma-xdg-desktop-portal-kde.service"] in command_runner.calls


def test_open_kde_apps_reload_palette_and_icons_twice(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    """Running KDE apps recolor icons with the palette they had a moment before; a second round lines them up."""
    write_breeze_schemes(configuration)
    build(configuration, command_runner).apply_appearance.execute(Appearance())
    signals = [call[call.index("--signal") + 1 :] for call in command_runner.calls if call[:2] == ["gdbus", "emit"] and "--signal" in call]
    round_of_signals = [
        ["org.kde.KGlobalSettings.notifyChange", "0", "0"],
        ["org.kde.KGlobalSettings.notifyChange", "4", "0"],
        ["org.kde.KIconLoader.iconChanged", "0"],
    ]
    assert signals[-6:] == round_of_signals * 2


def test_generated_scheme_drops_the_base_translated_names(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    write_breeze_schemes(configuration)
    light = configuration.data_dirs[0] / "color-schemes" / "BreezeLight.colors"
    light.write_text(light.read_text() + "\n[General]\nName=Breeze Light\nName[pt_BR]=Breeze Light\n")
    appearance = Appearance()
    appearance.themes.color_scheme = "BreezeLight"
    build(configuration, command_runner).apply_appearance.execute(appearance)
    general = generated_scheme(configuration)["General"]
    assert general["Name"].startswith("Chameleon-")
    assert not any(key.startswith("Name[") for key in general)


def test_custom_scheme_is_saved_for_qt_and_applied_to_gtk(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    actions = build(configuration, command_runner)
    scheme = actions.save_custom_scheme.execute("Midnight Teal", background="#10202a", surface="#162c38", header="#0b1820", text="#e6f2f5")
    assert scheme.identifier == "custom:midnight-teal" and scheme.kde_name == "Custom-midnight-teal"
    qt_file = configuration.data_home / "color-schemes" / "Custom-midnight-teal.colors"
    sections = IniEditor().read(qt_file)
    assert sections["Colors:Header"]["BackgroundNormal"] == "11,24,32"
    assert sections["Colors:View"]["BackgroundNormal"] == "22,44,56"
    assert "Custom-midnight-teal" in make_catalog(configuration, command_runner).kde_color_schemes.available()

    appearance = Appearance()
    appearance.themes.color_scheme = scheme.identifier
    report = actions.apply_appearance.execute(appearance)
    assert not report.failures, report.failures
    gtk3_css = (configuration.config_home / "gtk-3.0" / "gtk.css").read_text()
    gtk4_css = (configuration.config_home / "gtk-4.0" / "gtk.css").read_text()
    assert "@define-color theme_bg_color #10202a;" in gtk3_css
    assert "@media (prefers-color-scheme: dark) {" in gtk4_css and "--headerbar-bg-color: #0b1820;" in gtk4_css and "--window-bg-color: #10202a;" in gtk4_css
    # Named colors would hold open apps to this scheme when the style changes.
    assert "@define-color" not in gtk4_css
    assert command_runner.gsettings_values[f"{INTERFACE}/color-scheme"] == "'prefer-dark'"
    assert generated_scheme(configuration)["General"]["X-Chameleon-Base"] == "Custom-midnight-teal"

    captured = actions.capture_appearance.execute()
    assert captured.themes.color_scheme == "custom:midnight-teal"


def test_editing_keeps_the_scheme_identity_and_deleting_removes_both_files(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    actions = build(configuration, command_runner)
    scheme = actions.save_custom_scheme.execute("Paper", background="#f4efe6", surface="#fffaf2", header="#e8dfd0", text="#2b2620")
    edited = actions.save_custom_scheme.execute("Paper Warm", background="#f6ecdc", surface="#fffaf2", header="#e8dfd0", text="#2b2620", replacing=scheme)
    assert edited.slug == scheme.slug
    assert [found.name for found in make_catalog(configuration, command_runner).custom_schemes.available()] == ["Paper Warm"]
    assert actions.save_custom_scheme.execute("Paper", background="#ffffff", surface="#ffffff", header="#eeeeee", text="#000000").slug == "paper-2"
    actions.delete_custom_scheme.execute(edited)
    assert not (configuration.data_home / "color-schemes" / "Custom-paper.colors").exists()
    assert make_catalog(configuration, command_runner).custom_schemes.find("custom:paper") is None


def test_unreadable_custom_scheme_is_refused(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    with pytest.raises(SafeError):
        build(configuration, command_runner).save_custom_scheme.execute("Fog", background="#f0f0f0", surface="#ffffff", header="#e0e0e0", text="#fafafa")


def test_folder_theme_is_not_rebuilt_when_nothing_changed(configuration: Configuration, command_runner: FakeCommandRunner) -> None:
    theme = configuration.data_dirs[0] / "icons" / "Base"
    (theme / "48x48" / "places").mkdir(parents=True)
    (theme / "index.theme").write_text("[Icon Theme]\nName=Base\nDirectories=48x48/places\n\n[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n")
    (theme / "48x48" / "places" / "folder.svg").write_text('<svg><path fill="#5294e2"/></svg>')
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.icons.theme = "Base"
    appearance.colors.accent = "#16a085"
    actions.apply_appearance.execute(appearance)
    caches = len([call for call in command_runner.calls if call[0] == "gtk-update-icon-cache"])
    actions.apply_appearance.execute(appearance)
    assert len([call for call in command_runner.calls if call[0] == "gtk-update-icon-cache"]) == caches
    appearance.colors.accent = "#e01b24"
    actions.apply_appearance.execute(appearance)
    assert len([call for call in command_runner.calls if call[0] == "gtk-update-icon-cache"]) == caches + 1
