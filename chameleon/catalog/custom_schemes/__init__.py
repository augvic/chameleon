import re
from pathlib import Path

from ...configuration import Configuration
from ...errors import SafeError
from ...models import CustomScheme
from ...serialization.custom_scheme_codec import CustomSchemeCodec

PREFIX = "custom:"


class CustomSchemes:
    """The color schemes the user created, stored as small JSON files in Chameleon's data folder."""

    def __init__(self, configuration: Configuration, codec: CustomSchemeCodec) -> None:
        self.directory = configuration.application_data / "schemes"
        self.codec = codec

    def available(self) -> list[CustomScheme]:
        if not self.directory.is_dir():
            return []
        schemes: list[CustomScheme] = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                schemes.append(self.codec.loads(path.read_text(encoding="utf-8"), path.stem))
            except (OSError, SafeError):
                continue
        return sorted(schemes, key=lambda scheme: scheme.name.lower())

    def find(self, identifier: str) -> CustomScheme | None:
        slug = identifier.removeprefix(PREFIX)
        return next((scheme for scheme in self.available() if scheme.slug == slug), None)

    def find_by_kde_name(self, kde_name: str) -> CustomScheme | None:
        return next((scheme for scheme in self.available() if scheme.kde_name == kde_name), None)

    def path(self, slug: str) -> Path:
        return self.directory / f"{slug}.json"

    def slug_for(self, name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "scheme"

    def is_custom(self, identifier: str) -> bool:
        return identifier.startswith(PREFIX)
