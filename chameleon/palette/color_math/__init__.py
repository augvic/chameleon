import colorsys
import re

HEX_PATTERN = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

GNOME_ACCENTS: dict[str, str] = {
    "blue": "#3584e4",
    "teal": "#2190a4",
    "green": "#3a944a",
    "yellow": "#c88800",
    "orange": "#ed5b00",
    "red": "#e62d42",
    "pink": "#d56199",
    "purple": "#9141ac",
    "slate": "#6f8396",
}

RGB = tuple[int, int, int]


class ColorMath:
    def is_valid(self, value: str) -> bool:
        return HEX_PATTERN.match(value.strip()) is not None

    def normalize(self, value: str) -> str:
        match = HEX_PATTERN.match(value.strip())
        if match is None:
            raise ValueError(f"Invalid color: {value}")
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(character * 2 for character in digits)
        return "#" + digits[-6:].lower()

    def to_rgb(self, value: str) -> RGB:
        digits = self.normalize(value)[1:]
        return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)

    def from_rgb(self, rgb: tuple[float, float, float]) -> str:
        return "#" + "".join(f"{max(0, min(255, round(channel))):02x}" for channel in rgb)

    def to_hls(self, value: str) -> tuple[float, float, float]:
        red, green, blue = self.to_rgb(value)
        return colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)

    def from_hls(self, hue: float, lightness: float, saturation: float) -> str:
        red, green, blue = colorsys.hls_to_rgb(hue % 1.0, self.clamp(lightness), self.clamp(saturation))
        return self.from_rgb((red * 255, green * 255, blue * 255))

    def mix(self, first: str, second: str, ratio: float) -> str:
        a, b = self.to_rgb(first), self.to_rgb(second)
        return self.from_rgb(tuple(a[index] * (1 - ratio) + b[index] * ratio for index in range(3)))  # type: ignore[arg-type]

    def luminance(self, value: str) -> float:
        def linear(channel: int) -> float:
            scaled = channel / 255
            return scaled / 12.92 if scaled <= 0.03928 else ((scaled + 0.055) / 1.055) ** 2.4

        red, green, blue = self.to_rgb(value)
        return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)

    def readable_foreground(self, background: str) -> str:
        return "#000000" if self.luminance(background) > 0.35 else "#ffffff"

    def nearest_gnome_accent(self, value: str) -> str:
        hue, lightness, saturation = self.to_hls(value)
        if saturation < 0.18:
            return "slate"

        def distance(candidate: str) -> float:
            other_hue, other_lightness, other_saturation = self.to_hls(candidate)
            hue_gap = min(abs(hue - other_hue), 1 - abs(hue - other_hue))
            return hue_gap * 4 + abs(lightness - other_lightness) + abs(saturation - other_saturation) * 0.5

        return min(GNOME_ACCENTS, key=lambda name: distance(GNOME_ACCENTS[name]))

    def to_kde(self, value: str) -> str:
        return ",".join(str(channel) for channel in self.to_rgb(value))

    def to_qt_argb(self, value: str) -> str:
        return "#ff" + self.normalize(value)[1:]

    def clamp(self, value: float) -> float:
        return max(0.0, min(1.0, value))
