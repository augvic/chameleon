from ...models import FontSpec

HINT_STYLES: dict[str, str] = {"none": "hintnone", "slight": "hintslight", "medium": "hintmedium", "full": "hintfull"}


class FontFormatter:
    def size_text(self, size: float) -> str:
        return str(int(size)) if float(size).is_integer() else f"{size:g}"

    def gtk(self, font: FontSpec) -> str:
        return f"{font.family} {self.size_text(font.size)}"

    def parse_gtk(self, raw: str, fallback: FontSpec) -> FontSpec:
        text = raw.strip().strip("'\"")
        family, _, size = text.rpartition(" ")
        try:
            return FontSpec(family.strip() or fallback.family, float(size))
        except ValueError:
            return FontSpec(text or fallback.family, fallback.size)

    def qt5(self, font: FontSpec) -> str:
        return f"{font.family},{self.size_text(font.size)},-1,5,50,0,0,0,0,0"

    def qt6(self, font: FontSpec) -> str:
        return f"{font.family},{self.size_text(font.size)},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"

    def parse_qt(self, raw: str, fallback: FontSpec) -> FontSpec:
        parts = raw.strip().strip('"').split(",")
        try:
            return FontSpec(parts[0], float(parts[1]))
        except (IndexError, ValueError):
            return fallback

    def hint_style(self, hinting: str) -> str:
        return HINT_STYLES.get(hinting, "hintslight")

    def xft_rgba(self, antialiasing: str) -> str:
        return "rgb" if antialiasing == "rgba" else "none"
