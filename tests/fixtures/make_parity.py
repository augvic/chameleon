"""Writes parity.json: what Chameleon (Python) computes, for Theme My GNOME's tests to compare against.

Run from the repository root while both live here: .venv/bin/python tests/fixtures/make_parity.py
"""

import json
from pathlib import Path

from chameleon.models import CustomScheme
from chameleon.palette import AccentStylesheet, ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer
from chameleon.palette.border_gradient import BorderGradient
from chameleon.serialization import AppearanceCodec

math = ColorMath()
gradient = BorderGradient()
colors = ["#3584e4", "#10202a", "#e6f2f5", "#ffffff", "#000000", "#c88800", "#808080", "#f4efe6", "#e66100", "#abc", "#7f3fbf"]
out: dict[str, object] = {
    "hls": {color: list(math.to_hls(color)) for color in colors},
    "from_hls": [[h, l, s, math.from_hls(h, l, s)] for h in (0, 0.1, 0.33, 0.5, 0.75, 0.99) for l in (0.1, 0.5, 0.8) for s in (0, 0.4, 1)],
    "mix": [[a, b, r, math.mix(a, b, r)] for a in colors[:5] for b in colors[5:8] for r in (0.08, 0.5)],
    "luminance": {color: math.luminance(color) for color in colors},
    "readable": {color: math.readable_foreground(color) for color in colors},
    "nearest": {color: math.nearest_gnome_accent(color) for color in colors},
    "kde": {color: math.to_kde(color) for color in colors},
}

parsed = {}
for text in ["rgba(33ccffee) rgba(00ff99ee) 45deg", "'rgba(595959aa)'", "#f00 0x80ff0000 -90deg", "rgba(255, 0, 0, 0.5)", "banana", "", "rgb(ff0000)"]:
    result = gradient.parse(text)
    parsed[text] = None if result is None else {"colors": result.colors, "angle": result.angle}
out["gradients"] = parsed
out["formats"] = [[cs, a, gradient.format(cs, a)] for cs, a in ((["#33ccff", "#00ff99ee"], 45), (["#595959"], 10), (["#ff0000", "#00ff00", "#0000ff"], 370))]

legacy = (
    '{"format": "chameleon-profile", "version": 1, "appearance": {"name": "Old", "themes": {"color_scheme": "prefer-dark", '
    '"qt_color_scheme": "Custom-ocean"}, "colors": {"accent": "#E66100"}, "fonts": {"window_title": {"family": "Inter", "size": 12}, '
    '"app_fonts": [{"application": "kitty", "font": {"family": "Fira Code", "size": 13}}]}, "wallpaper": {"lock_screen": "/a.png", '
    '"fit": "scaled"}, "window_borders": {"focused": ["#33CCFFFF", "#00ff9980"]}}}'
)
codec = AppearanceCodec(math)
out["legacy_profile"] = legacy
out["legacy_dump"] = json.loads(codec.dumps(codec.loads(legacy)))

builder = CustomSchemeBuilder(math)
schemes = {
    "paper": CustomScheme("Paper", "paper", "#f4efe6", "#fffaf2", "#e8dfd0", "#2b2620"),
    "glass": CustomScheme("Glass", "glass", "#10202a", "#162c38", "#0b1820", "#e6f2f5", opacity=80, blur=50),
    "contrast": CustomScheme("Contrast", "contrast", "#ffffff", "#f0f0f0", "#202020", "#101010", opacity=65, blur=0),
}
out["schemes"] = {
    slug: {
        "fields": [scheme.name, scheme.slug, scheme.background, scheme.surface, scheme.header, scheme.text, scheme.opacity, scheme.blur],
        "dark": builder.is_dark(scheme),
        "header_text": builder.header_text(scheme),
        "gtk3": builder.gtk3_rules(scheme),
        "gtk4": builder.gtk4_rules(scheme),
        "kde": builder.render_kde(builder.kde_sections(scheme)),
    }
    for slug, scheme in schemes.items()
}
accents = AccentStylesheet(math)
out["accents"] = {accent: {"gtk3": accents.gtk3_rules(accent), "gtk4": accents.gtk4_rules(accent)} for accent in ("#3584e4", "#F6D32D", "#2b2620")}
qt = QtPaletteBuilder(math)
out["qt_palettes"] = {f"{dark}:{accent}": qt.qt_ct_scheme(dark, accent) for dark in (False, True) for accent in ("#3584e4", "#e66100")}
svg = (
    '<svg><path style="fill:#3584e4"/><path fill="#1c71d8"/><path style="fill:#3584e4;stroke:#99c1f1"/>'
    '<path style="fill:#ffffff"/><path style="fill:#c0bfbc"/><stop style="stop-color:#62a0ea"/></svg>'
)
recolorer = SvgRecolorer(math)
out["svg"] = svg
out["recolored"] = {target: recolorer.recolor(svg, target) for target in ("#e66100", "#26a269", "#9141ac")}

target = Path(__file__).with_name("parity.json")
target.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(f"Wrote {target}")
