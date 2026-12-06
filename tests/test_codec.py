import pytest

from chameleon.errors import ProfileFormatError
from chameleon.models import AppFont, Appearance, FontSpec
from chameleon.palette import ColorMath
from chameleon.serialization import AppearanceCodec


def test_round_trip_keeps_every_field() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance(name="Night")
    appearance.themes.gtk_color_scheme = "dark"
    appearance.themes.qt_color_scheme = "KvArcDark"
    appearance.colors.accent = "#e66100"
    appearance.fonts.app_fonts.append(AppFont("kitty", FontSpec("JetBrains Mono", 12.5)))
    appearance.portals.interfaces["org.freedesktop.impl.portal.FileChooser"] = "kde"
    assert codec.loads(codec.dumps(appearance)) == appearance


def test_rejects_foreign_json() -> None:
    with pytest.raises(ProfileFormatError):
        AppearanceCodec(ColorMath()).loads('{"hello": 1}')


def test_rejects_bad_color() -> None:
    codec = AppearanceCodec(ColorMath())
    text = codec.dumps(Appearance()).replace('"#3584e4"', '"blue"', 1)
    with pytest.raises(ProfileFormatError):
        codec.loads(text)


def test_ignores_settings_removed_from_older_profiles() -> None:
    codec = AppearanceCodec(ColorMath())
    text = codec.dumps(Appearance()).replace('"portals"', '"sync": {"qt_follows_gtk": false},\n    "disabled_targets": ["hyprland"],\n    "portals"')
    assert codec.loads(text) == Appearance()


def test_old_profiles_take_light_or_dark_from_their_color_scheme() -> None:
    codec = AppearanceCodec(ColorMath())
    text = codec.dumps(Appearance()).replace(
        '"gtk_color_scheme": "light",\n      "qt_color_scheme": "BreezeLight"', '"gtk": "Breeze", "kvantum": "KvArc", "color_scheme": "prefer-dark"'
    )
    themes = codec.loads(text).themes
    assert (themes.gtk_color_scheme, themes.qt_color_scheme) == ("dark", "BreezeDark")
    assert codec.loads(codec.dumps(Appearance()).replace('"qt_color_scheme": "BreezeLight"', '"qt_color_scheme": "dark"')).themes.qt_color_scheme == "BreezeDark"


def test_custom_gtk_scheme_round_trips() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance()
    appearance.themes.gtk_color_scheme = "custom:midnight-teal"
    assert codec.loads(codec.dumps(appearance)).themes.gtk_color_scheme == "custom:midnight-teal"
