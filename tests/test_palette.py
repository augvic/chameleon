from chameleon.palette import ColorMath, QtPaletteBuilder, SvgRecolorer


def test_nearest_gnome_accent() -> None:
    math = ColorMath()
    assert math.nearest_gnome_accent("#3584e4") == "blue"
    assert math.nearest_gnome_accent("#e01b24") == "red"
    assert math.nearest_gnome_accent("#808080") == "slate"


def test_readable_foreground() -> None:
    math = ColorMath()
    assert math.readable_foreground("#ffffff") == "#000000"
    assert math.readable_foreground("#1c71d8") == "#ffffff"


def test_qt_scheme_has_21_colors_per_group() -> None:
    scheme = QtPaletteBuilder(ColorMath()).qt_ct_scheme(True, "#e66100")
    active = next(line for line in scheme.splitlines() if line.startswith("active_colors="))
    assert len(active.split("=", 1)[1].split(", ")) == 21
    assert "#ffe66100" in active


def test_svg_recolor_moves_dominant_color_to_target_and_keeps_greys() -> None:
    svg = '<path fill="#5294e2"/><path fill="#5294e2"/><path fill="#3a6fb0"/><path fill="#ffffff"/>'
    result = SvgRecolorer(ColorMath()).recolor(svg, "#e53935")
    assert result.count("#e53935") == 2
    assert "#ffffff" in result
    assert "#5294e2" not in result
