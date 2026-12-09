import pytest

from chameleon.errors import ProfileFormatError
from chameleon.models import AppFont, Appearance, FontSpec
from chameleon.palette import ColorMath
from chameleon.serialization import AppearanceCodec


def test_round_trip_keeps_every_field() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance(name="Night")
    appearance.themes.color_scheme = "KvArcDark"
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


def legacy_profile(themes: str) -> str:
    """A profile in the format used before GTK and Qt shared one scheme."""
    text = AppearanceCodec(ColorMath()).dumps(Appearance())
    return text.replace('"color_scheme": "adwaita:light"', themes)


@pytest.mark.parametrize(
    ("themes", "expected"),
    [
        ('"gtk": "Breeze", "kvantum": "KvArc", "color_scheme": "prefer-dark"', "adwaita:dark"),
        ('"color_scheme": "default"', "adwaita:light"),
        ('"gtk_color_scheme": "light", "qt_color_scheme": "BreezeLight"', "adwaita:light"),
        ('"gtk_color_scheme": "dark", "qt_color_scheme": "BreezeDark"', "adwaita:dark"),
        ('"gtk_color_scheme": "light", "qt_color_scheme": "dark"', "adwaita:light"),
        ('"qt_color_scheme": "dark"', "adwaita:dark"),
        ('"gtk_color_scheme": "custom:gtk-scheme", "qt_color_scheme": "Custom-gtk-scheme"', "custom:gtk-scheme"),
        ('"gtk_color_scheme": "light", "qt_color_scheme": "Custom-paper"', "custom:paper"),
        ('"gtk_color_scheme": "light", "qt_color_scheme": "KvArcDark"', "KvArcDark"),
        ('"kde_color_scheme": "Nordic"', "Nordic"),
    ],
)
def test_old_profiles_get_one_scheme_for_the_whole_desktop(themes: str, expected: str) -> None:
    assert AppearanceCodec(ColorMath()).loads(legacy_profile(themes)).themes.color_scheme == expected


def test_custom_scheme_round_trips() -> None:
    codec = AppearanceCodec(ColorMath())
    appearance = Appearance()
    appearance.themes.color_scheme = "custom:midnight-teal"
    assert codec.loads(codec.dumps(appearance)).themes.color_scheme == "custom:midnight-teal"

