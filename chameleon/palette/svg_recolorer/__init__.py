import re
from collections import Counter

from ..color_math import ColorMath

COLOR_PATTERN = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
MINIMUM_SATURATION = 0.12


class SvgRecolorer:
    """Moves the saturated colors of an icon onto a target hue, keeping relative light and shade."""

    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def recolor(self, svg: str, target: str) -> str:
        dominant = self.dominant_color(svg)
        if dominant is None:
            return svg
        target_hue, target_lightness, target_saturation = self.color_math.to_hls(target)
        _, dominant_lightness, dominant_saturation = self.color_math.to_hls(dominant)

        def replace(match: re.Match[str]) -> str:
            hue, lightness, saturation = self.color_math.to_hls(match.group(0))
            if saturation < MINIMUM_SATURATION:
                return match.group(0)
            new_lightness = target_lightness + (lightness - dominant_lightness)
            new_saturation = target_saturation * (saturation / dominant_saturation if dominant_saturation else 1.0)
            return self.color_math.from_hls(target_hue, new_lightness, new_saturation)

        return COLOR_PATTERN.sub(replace, svg)

    def dominant_color(self, svg: str) -> str | None:
        counts: Counter[str] = Counter()
        for match in COLOR_PATTERN.finditer(svg):
            color = self.color_math.normalize(match.group(0))
            if self.color_math.to_hls(color)[2] >= MINIMUM_SATURATION:
                counts[color] += 1
        return counts.most_common(1)[0][0] if counts else None
