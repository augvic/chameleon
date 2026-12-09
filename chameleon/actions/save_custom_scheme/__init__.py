from ...catalog import CustomSchemes
from ...configuration import Configuration
from ...errors import SafeError
from ...models import CustomScheme
from ...palette import ColorMath, CustomSchemeBuilder
from ...serialization import CustomSchemeCodec
from ...serialization.custom_scheme_codec import MINIMUM_OPACITY


class SaveCustomScheme:
    """Stores a custom scheme and writes its KDE color scheme right away, so Qt lists it at once."""

    def __init__(
        self,
        configuration: Configuration,
        custom_schemes: CustomSchemes,
        codec: CustomSchemeCodec,
        builder: CustomSchemeBuilder,
        color_math: ColorMath,
    ) -> None:
        self.kde_directory = configuration.data_home / "color-schemes"
        self.custom_schemes = custom_schemes
        self.codec = codec
        self.builder = builder
        self.color_math = color_math

    def execute(
        self, name: str, background: str, surface: str, header: str, text: str, replacing: CustomScheme | None = None, opacity: int = 100, blur: int = 0,
    ) -> CustomScheme:
        name = name.strip()
        if not name:
            raise SafeError("Give the color scheme a name.")
        if self.color_math.luminance(background) > 0.5 and self.color_math.luminance(text) > 0.5:
            raise SafeError("The text color has too little contrast with the background to be readable.")
        if self.color_math.luminance(background) < 0.05 and self.color_math.luminance(text) < 0.05:
            raise SafeError("The text color has too little contrast with the background to be readable.")
        slug = replacing.slug if replacing is not None else self.unique_slug(name)
        scheme = CustomScheme(
            name=name,
            slug=slug,
            background=self.color_math.normalize(background),
            surface=self.color_math.normalize(surface),
            header=self.color_math.normalize(header),
            text=self.color_math.normalize(text),
            opacity=max(MINIMUM_OPACITY, min(100, opacity)),
            blur=max(0, min(100, blur)),
        )
        path = self.custom_schemes.path(slug)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.codec.dumps(scheme), encoding="utf-8")
        self.kde_directory.mkdir(parents=True, exist_ok=True)
        (self.kde_directory / f"{scheme.kde_name}.colors").write_text(self.builder.render_kde(self.builder.kde_sections(scheme)), encoding="utf-8")
        return scheme

    def unique_slug(self, name: str) -> str:
        base = self.custom_schemes.slug_for(name)
        slug = base
        counter = 2
        while self.custom_schemes.path(slug).exists():
            slug = f"{base}-{counter}"
            counter += 1
        return slug
