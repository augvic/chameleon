import json
from pathlib import Path

import pytest

from chameleon.backends.blur_my_shell import BlurMyShell
from chameleon.backends.blur_my_shell.variant_dictionary import VariantDictionary
from chameleon.backends.kvantum_scheme_theme.theme_painter import ThemePainter
from chameleon.configuration import Configuration
from chameleon.environment import ExtensionSettings
from chameleon.models import Appearance, CustomScheme
from chameleon.palette import ColorMath, CustomSchemeBuilder
from chameleon.serialization import CustomSchemeCodec

from .conftest import FakeCommandRunner
from .test_apply_and_restore import build
from .test_gtk_scheme_theme import gtk_theme, install_adw_gtk3
from .test_shell_extensions import BLUR_SCHEMA, BlurRunner, install_blur

GLASS = CustomScheme("Glass", "glass", "#10202a", "#162c38", "#0b1820", "#e6f2f5", opacity=80, blur=50)
KVCONFIG = """[%General]
author=Someone
composite=true
translucent_windows=false
reduce_window_opacity=0
blurring=false

[GeneralColors]
window.color=#353535
base.color=#2d2d2d
highlight.color=#15539e
text.color=white
window.text.color=white

[PanelButtonCommand]
text.normal.color=white
text.focus.color=#ffffff
"""
SVG = '<svg><rect style="fill:#353535"/><rect style="fill:#1b1b1b"/><rect style="fill:#15539e"/><rect style="fill:#ffffff"/></svg>'


def test_opacity_and_blur_are_stored_with_the_scheme_and_old_schemes_stay_opaque() -> None:
    codec = CustomSchemeCodec(ColorMath())
    assert codec.loads(codec.dumps(GLASS), "glass") == GLASS
    old = json.loads(codec.dumps(GLASS))
    del old["opacity"], old["blur"]
    loaded = codec.loads(json.dumps(old), "glass")
    assert (loaded.opacity, loaded.blur, loaded.translucent) == (100, 0, False)
    wild = json.loads(codec.dumps(GLASS)) | {"opacity": 5, "blur": 300}
    assert (codec.loads(json.dumps(wild), "glass").opacity, codec.loads(json.dumps(wild), "glass").blur) == (40, 100)


def test_gtk_backgrounds_let_the_desktop_through_while_menus_and_dialogs_stay_solid() -> None:
    builder = CustomSchemeBuilder(ColorMath())
    gtk4 = "\n".join(builder.gtk4_rules(GLASS))
    assert "@define-color window_bg_color rgba(16, 32, 42, 0.80);" in gtk4 and "--view-bg-color: rgba(22, 44, 56, 0.80);" in gtk4
    assert "@define-color popover_bg_color #162c38;" in gtk4 and "@define-color dialog_bg_color #10202a;" in gtk4
    assert "@define-color window_fg_color #e6f2f5;" in gtk4
    gtk3 = "\n".join(builder.gtk3_rules(GLASS))
    assert "@define-color theme_bg_color rgba(16, 32, 42, 0.80);" in gtk3
    opaque = CustomScheme("Solid", "solid", "#10202a", "#162c38", "#0b1820", "#e6f2f5")
    assert "rgba" not in "\n".join(builder.gtk4_rules(opaque) + builder.gtk3_rules(opaque))


def test_widget_backgrounds_let_the_window_through_but_menus_stay_solid() -> None:
    painter = ThemePainter(ColorMath())
    base, scheme = ("#353535", "#ffffff", "#15539e"), ("#10202a", "#e6f2f5", "#e66100")
    svg = (
        '<svg><path id="button-normal" style="fill:#2d2d2d;fill-rule:evenodd"/><path id="menu-normal" style="fill:#2d2d2d"/>'
        '<stop style="stop-color:#1b1b1b;stop-opacity:0.5"/><path id="arrow-normal" style="fill:#ffffff"/>'
        '<path id="focus" style="fill:#15539e"/></svg>'
    )
    painted = painter.paint_svg(svg, base, scheme, 0.4)
    assert 'id="button-normal" style="fill:#' in painted and "fill-rule:evenodd;fill-opacity:0.400" in painted
    assert 'id="menu-normal" style="fill:#' in painted and painted.count("fill-opacity") == 1
    assert "stop-opacity:0.200" in painted
    assert "#2d2d2d" not in painted and "#15539e" not in painted


def test_kvantum_theme_colors_move_onto_the_scheme() -> None:
    painter = ThemePainter(ColorMath())
    base, scheme = ("#353535", "#ffffff", "#15539e"), ("#10202a", "#e6f2f5", "#e66100")
    painted = painter.paint(SVG + "\ntext.color=white\ninactive.text.color=#ffffffc8", base, scheme)
    assert "fill:#10202a" in painted and "fill:#e6f2f5" in painted
    # Darker than the background (a sunken field) stays darker, in the scheme's hue; the highlight takes the accent.
    sunken = painted.split('fill:')[2][:7]
    assert ColorMath().to_hls(sunken)[1] < ColorMath().to_hls("#10202a")[1]
    highlight = painted.split('fill:')[3][:7]
    assert abs(ColorMath().to_hls(highlight)[0] - ColorMath().to_hls("#e66100")[0]) < 0.02
    assert "text.color=#e6f2f5" in painted and "inactive.text.color=#e6f2f5c8" in painted


def install_kvantum(configuration: Configuration, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("KvGnome", "KvGnomeDark"):
        folder = configuration.data_dirs[0] / "Kvantum" / name
        folder.mkdir(parents=True)
        (folder / f"{name}.kvconfig").write_text(KVCONFIG)
        (folder / f"{name}.svg").write_text(SVG)
    plugin = configuration.data_dirs[0] / "libkvantum.so"
    plugin.write_text("")
    monkeypatch.setattr("chameleon.catalog.kvantum_themes.STYLE_PLUGINS", (plugin,))


def save_glass(actions) -> CustomScheme:  # type: ignore[no-untyped-def]
    return actions.save_custom_scheme.execute("Glass", "#10202a", "#162c38", "#0b1820", "#e6f2f5", opacity=80, blur=50)  # type: ignore[no-any-return]


def test_a_translucent_scheme_reaches_gtk_qt_and_the_compositor(configuration: Configuration, command_runner: FakeCommandRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    install_adw_gtk3(configuration)
    install_kvantum(configuration, monkeypatch)
    actions = build(configuration, command_runner)
    appearance = Appearance()
    appearance.themes.color_scheme = save_glass(actions).identifier
    assert not actions.apply_appearance.execute(appearance).failures
    theme = configuration.data_home / "themes" / gtk_theme(command_runner)
    assert "rgba(16, 32, 42, 0.80)" in (theme / "gtk-3.0" / "gtk.css").read_text()
    assert "--window-bg-color: rgba(16, 32, 42, 0.80);" in (configuration.config_home / "gtk-4.0" / "gtk.css").read_text()
    kvantum = configuration.config_home / "Kvantum"
    name = (kvantum / "kvantum.kvconfig").read_text().split("theme=")[1].strip()
    assert name.startswith("Chameleon-Qt-")
    kvconfig = (kvantum / name / f"{name}.kvconfig").read_text()
    assert "translucent_windows=true" in kvconfig and "reduce_window_opacity=0" in kvconfig and "blurring=true" in kvconfig
    # The window is drawn by its own element at the scheme's opacity; panels and views fill with a light layer.
    assert "[WindowTranslucent]\ninterior=true\ninterior.element=window" in kvconfig and "transparent_dolphin_view=true" in kvconfig
    assert "window.color=#10202a66" in kvconfig and "base.color=#162c3866" in kvconfig and "text.color=#e6f2f5\n" in kvconfig
    assert "text.normal.color=#e6f2f5" in kvconfig and "author=Someone" in kvconfig
    svg = (kvantum / name / f"{name}.svg").read_text()
    assert 'id="window-normal"' in svg and "fill:#10202a;fill-opacity:0.80" in svg
    assert "style=kvantum" in (configuration.config_home / "qt6ct" / "qt6ct.conf").read_text()
    hyprland = (configuration.config_home / "hypr" / "chameleon.conf").read_text()
    assert "decoration:blur:enabled = true" in hyprland and "decoration:blur:size = 8" in hyprland
    # An opaque scheme goes back to the usual Qt style, with no translucent theme left behind.
    appearance.themes.color_scheme = "adwaita:dark"
    assert not actions.apply_appearance.execute(appearance).failures
    assert "style=kvantum" not in (configuration.config_home / "qt6ct" / "qt6ct.conf").read_text()
    assert "decoration:blur" not in (configuration.config_home / "hypr" / "chameleon.conf").read_text()


def test_blur_my_shell_blurs_behind_apps_and_gives_back_what_the_user_had(configuration: Configuration) -> None:
    install_blur(configuration)
    runner = BlurRunner({})
    schema = f"{BLUR_SCHEMA}.applications"
    runner.values[(schema, "blur")] = "false"
    runner.values[(schema, "sigma")] = "12"
    saved = configuration.application_data / "application-blur.json"
    backend = BlurMyShell(ExtensionSettings(runner, [configuration.data_home], "blur-my-shell@aunetx", BLUR_SCHEMA), VariantDictionary(), ColorMath(), saved)
    backend.blur_applications(GLASS)
    assert runner.values[(schema, "blur")] == "true" and runner.values[(schema, "enable-all")] == "true"
    assert runner.values[(schema, "opacity")] == "255" and runner.values[(schema, "sigma")] == "30"
    # A second translucent scheme does not take the translucent values for the user's own.
    backend.blur_applications(CustomScheme("More", "more", "#10202a", "#162c38", "#0b1820", "#e6f2f5", opacity=60, blur=100))
    assert runner.values[(schema, "sigma")] == "60"
    backend.blur_applications(CustomScheme("Solid", "solid", "#10202a", "#162c38", "#0b1820", "#e6f2f5"))
    assert runner.values[(schema, "blur")] == "false" and runner.values[(schema, "sigma")] == "12"
    assert not saved.exists()
    # Opaque schemes never touch what the user set themselves.
    runner.values[(schema, "blur")] = "true"
    backend.blur_applications(None)
    assert runner.values[(schema, "blur")] == "true"


def test_chameleon_s_own_window_follows_the_scheme_s_opacity() -> None:
    from chameleon.ui.application_theme import ApplicationTheme
    from chameleon.ui.scheme_palette import SchemeColors

    colors = SchemeColors("#10202a", "#e6f2f5", "#162c38", "#e6f2f5", "#2b404b", "#e6f2f5", "#0b1820", "#e6f2f5", "#3584e4", "#ffffff", "#3a4b55")
    theme = ApplicationTheme(None, None, ColorMath())  # type: ignore[arg-type]
    translucent = theme.surface_rules(colors, True, 0.75)
    assert "QWidget#chameleonSurface { background: rgba(16, 32, 42, 191); }" in translucent
    assert "QFrame#formSection { background: rgba(22, 44, 56, 102); }" in translucent
    solid = theme.surface_rules(colors, True, 1.0)
    assert "rgba(16, 32, 42, 255)" in solid and "rgba(22, 44, 56, 255)" in solid
