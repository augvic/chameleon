import re

from ...configuration import Configuration
from ...errors import SafeError
from ...models import Appearance, ProfileEntry
from ...serialization import AppearanceCodec


class SaveProfile:
    def __init__(self, configuration: Configuration, codec: AppearanceCodec) -> None:
        self.configuration = configuration
        self.codec = codec

    def execute(self, appearance: Appearance) -> ProfileEntry:
        name = appearance.name.strip()
        if not name:
            raise SafeError("Give the profile a name first.")
        path = self.configuration.profiles_directory / f"{self.slug(name)}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.codec.dumps(appearance), encoding="utf-8")
        return ProfileEntry(name, path)

    def slug(self, name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "profile"
