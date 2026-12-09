import re

from ....palette import ColorMath

# Hex colors, with Kvantum's optional alpha byte, and the two color names Kvantum's own themes use.
COLOR = re.compile(r"#(?P<hex>[0-9a-fA-F]{6})(?P<alpha>[0-9a-fA-F]{2})?\b|\b(?P<name>white|black)\b")
NAMED = {"white": "#ffffff", "black": "#000000"}
# Colors at least this saturated are the theme's highlight (selections, focus); the rest are its greys.
SATURATED = 0.25
# A grey this close to the base theme's background, or beyond it away from the text, fills a widget's background.
BACKGROUND_PLACE = 0.35
NEUTRAL_CHROMA = 0.12
TAG = re.compile(r"<[^<>]+>")
STYLE = re.compile(r'style="([^"]*)"')
IDENTIFIER = re.compile(r'\bid="([^"]*)"')
# Elements drawn over other content, kept solid as their text needs a background of its own: menus and tooltips.
SOLID_ELEMENTS = re.compile(r"^(menu($|-|item)|tooltip)")


class ThemePainter:
    """Moves a Kvantum theme's colors onto a color scheme, in its SVG and its kvconfig alike. Each grey keeps where
    it stood between the base theme's window background and its text, so frames, grooves and sunken fields keep
    their contrast in the scheme's own tones; saturated colors take the accent's hue, with their light and shade."""

    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def paint(self, text: str, base: tuple[str, str, str], scheme: tuple[str, str, str]) -> str:
        """base and scheme are (window background, text, highlight) of the base theme and of the scheme."""
        cache: dict[str, str] = {}

        def replace(match: re.Match[str]) -> str:
            original = NAMED[match.group("name")] if match.group("name") else f"#{match.group('hex')}"
            key = original.lower()
            if key not in cache:
                cache[key] = self.color(key, base, scheme)
            return cache[key] + (match.group("alpha") or "")

        return COLOR.sub(replace, text)

    def paint_svg(self, svg: str, base: tuple[str, str, str], scheme: tuple[str, str, str], layer: float) -> str:
        """Paints the SVG, and lets widget backgrounds (buttons, fields, bars) show what is behind them: their
        fills (plain or gradient) keep only `layer` of their opacity, over the window's own translucent background.
        Menus and tooltips stay solid. layer 1.0 changes no opacity."""

        pieces: list[str] = []
        last = 0
        for match in TAG.finditer(svg):
            pieces.append(self.paint(svg[last:match.start()], base, scheme))
            pieces.append(self.tag(match.group(0), base, scheme, layer))
            last = match.end()
        pieces.append(self.paint(svg[last:], base, scheme))
        return "".join(pieces)

    def tag(self, text: str, base: tuple[str, str, str], scheme: tuple[str, str, str], layer: float) -> str:
        identifier = IDENTIFIER.search(text)
        solid = layer >= 1.0 or (identifier is not None and SOLID_ELEMENTS.match(identifier.group(1)) is not None)
        pieces: list[str] = []
        last = 0
        for match in STYLE.finditer(text):
            pieces.append(self.paint(text[last:match.start()], base, scheme))
            declarations = self.paint(match.group(1), base, scheme) if solid else self.style(match.group(1), base, scheme, layer)
            pieces.append(f'style="{declarations}"')
            last = match.end()
        pieces.append(self.paint(text[last:], base, scheme))
        return "".join(pieces)

    def style(self, declarations: str, base: tuple[str, str, str], scheme: tuple[str, str, str], layer: float) -> str:
        properties: dict[str, str] = {}
        for declaration in declarations.split(";"):
            name, separator, value = declaration.partition(":")
            if separator:
                properties[name.strip()] = value.strip()
        for color_key, opacity_key in (("fill", "fill-opacity"), ("stop-color", "stop-opacity")):
            original = properties.get(color_key, "")
            if re.fullmatch(r"#[0-9a-fA-F]{6}", original) and self.is_background(original.lower(), base):
                try:
                    opacity = float(properties.get(opacity_key, "1"))
                except ValueError:
                    opacity = 1.0
                properties[opacity_key] = f"{opacity * layer:.3f}"
        painted = {name: self.paint(value, base, scheme) for name, value in properties.items()}
        return ";".join(f"{name}:{value}" for name, value in painted.items())

    def is_background(self, color: str, base: tuple[str, str, str]) -> bool:
        math = self.color_math
        red, green, blue = math.to_rgb(color)
        if (max(red, green, blue) - min(red, green, blue)) / 255 >= NEUTRAL_CHROMA:
            return False
        base_background, base_text = math.to_hls(base[0])[1], math.to_hls(base[1])[1]
        span = base_text - base_background
        place = (math.to_hls(color)[1] - base_background) / span if abs(span) > 0.05 else 0.0
        return place <= BACKGROUND_PLACE

    def color(self, color: str, base: tuple[str, str, str], scheme: tuple[str, str, str]) -> str:
        math = self.color_math
        hue, lightness, saturation = math.to_hls(color)
        if saturation >= SATURATED:
            _, base_lightness, base_saturation = math.to_hls(base[2])
            target_hue, target_lightness, target_saturation = math.to_hls(scheme[2])
            new_saturation = target_saturation * (saturation / base_saturation if base_saturation else 1.0)
            return math.from_hls(target_hue, math.clamp(target_lightness + lightness - base_lightness), math.clamp(new_saturation))
        base_background, base_text = math.to_hls(base[0])[1], math.to_hls(base[1])[1]
        span = base_text - base_background
        place = (lightness - base_background) / span if abs(span) > 0.05 else 0.0
        if 0.0 <= place <= 1.0:
            return math.mix(scheme[0], scheme[1], place)
        # Beyond the background, away from the text (sunken fields, shadows): the background, moved as far.
        scheme_hue, scheme_lightness, scheme_saturation = math.to_hls(scheme[0])
        scheme_span = math.to_hls(scheme[1])[1] - scheme_lightness
        direction = 1.0 if (scheme_span >= 0) == (span >= 0) else -1.0
        return math.from_hls(scheme_hue, math.clamp(scheme_lightness + (lightness - base_background) * direction), scheme_saturation)
