import re
from dataclasses import dataclass

TOKEN = re.compile(r"rgba?\([^)]*\)|0x[0-9a-fA-F]{8}|#[0-9a-fA-F]{3,8}|-?\d+(?:\.\d+)?deg|\S+")
PROFILE_COLOR = re.compile(r"^#([0-9a-f]{6}|[0-9a-f]{8})$")
MAX_COLORS = 10
DEFAULT_ANGLE = 45


@dataclass(frozen=True)
class Gradient:
    colors: list[str]
    angle: int


class BorderGradient:
    """Translates between Chameleon's border colors (#rrggbb, or #rrggbbaa when translucent) and the Hyprland
    gradient syntax Tiling My Gnome stores, such as ``rgba(33ccffee) rgba(00ff99ee) 45deg``."""

    def is_valid(self, color: str) -> bool:
        return PROFILE_COLOR.match(color.strip().lower()) is not None

    def normalize(self, color: str) -> str:
        """Opaque colors drop their alpha, so the common case reads like every other color in a profile."""
        value = color.strip().lower()
        if not self.is_valid(value):
            raise ValueError(f"Invalid border color: {color}")
        return value[:7] if value.endswith("ff") and len(value) == 9 else value

    def parse(self, text: str) -> Gradient | None:
        colors: list[str] = []
        angle = DEFAULT_ANGLE
        for token in TOKEN.findall(text.strip().strip("'\"")):
            if token.endswith("deg"):
                angle = round(float(token[:-3])) % 360
                continue
            color = self.parse_color(token)
            if color is None:
                return None
            colors.append(color)
        if not colors or len(colors) > MAX_COLORS:
            return None
        return Gradient(colors, angle)

    def format(self, colors: list[str], angle: int) -> str:
        channels = [self.rgba_digits(color) for color in colors[:MAX_COLORS]]
        joined = " ".join(f"rgba({digits})" for digits in channels)
        return f"{joined} {angle % 360}deg" if len(channels) > 1 else joined

    def rgba_digits(self, color: str) -> str:
        value = self.normalize(color)[1:]
        return value if len(value) == 8 else value + "ff"

    def parse_color(self, token: str) -> str | None:
        lower = token.lower()
        functional = re.fullmatch(r"(rgba?)\((.*)\)", lower)
        if functional is not None:
            body = functional.group(2).strip()
            if "," in body:
                return self.decimal_color(body)
            length = 8 if functional.group(1) == "rgba" else 6
            return self.hex_color(body, length)
        if lower.startswith("0x"):
            digits = lower[2:]
            return self.hex_color(digits[2:] + digits[:2], 8)
        if lower.startswith("#"):
            digits = lower[1:]
            if len(digits) in (3, 4):
                digits = "".join(character * 2 for character in digits)
            return self.hex_color(digits, 8 if len(digits) == 8 else 6)
        return None

    def hex_color(self, digits: str, length: int) -> str | None:
        if re.fullmatch(f"[0-9a-f]{{{length}}}", digits) is None:
            return None
        return self.normalize("#" + digits)

    def decimal_color(self, body: str) -> str | None:
        try:
            parts = [float(part) for part in body.split(",")]
        except ValueError:
            return None
        if not 3 <= len(parts) <= 4:
            return None
        red, green, blue = (max(0, min(255, round(part))) for part in parts[:3])
        alpha = max(0, min(255, round(parts[3] * 255))) if len(parts) == 4 else 255
        return self.normalize(f"#{red:02x}{green:02x}{blue:02x}{alpha:02x}")
