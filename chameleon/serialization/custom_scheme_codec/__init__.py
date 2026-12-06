import json

from ...errors import ProfileFormatError
from ...models import CustomScheme
from ...palette import ColorMath

FORMAT_NAME = "chameleon-color-scheme"
FORMAT_VERSION = 1
COLOR_FIELDS = ("background", "surface", "header", "text")


class CustomSchemeCodec:
    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def dumps(self, scheme: CustomScheme) -> str:
        document = {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "name": scheme.name,
            **{field: getattr(scheme, field) for field in COLOR_FIELDS},
        }
        return json.dumps(document, indent=2, ensure_ascii=False) + "\n"

    def loads(self, text: str, slug: str) -> CustomScheme:
        try:
            document = json.loads(text)
        except json.JSONDecodeError as error:
            raise ProfileFormatError("The color scheme file is not valid JSON.") from error
        if not isinstance(document, dict) or document.get("format") != FORMAT_NAME:
            raise ProfileFormatError("This file is not a Chameleon color scheme.")
        name = document.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ProfileFormatError("The color scheme has no name.")
        colors: dict[str, str] = {}
        for field in COLOR_FIELDS:
            value = document.get(field)
            if not isinstance(value, str) or not self.color_math.is_valid(value):
                raise ProfileFormatError(f"The color scheme's '{field}' color is missing or invalid.")
            colors[field] = self.color_math.normalize(value)
        return CustomScheme(name=name.strip(), slug=slug, **colors)
