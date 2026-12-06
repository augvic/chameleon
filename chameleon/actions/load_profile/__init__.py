from ...models import Appearance, ProfileEntry
from ...serialization import AppearanceCodec


class LoadProfile:
    def __init__(self, codec: AppearanceCodec) -> None:
        self.codec = codec

    def execute(self, profile: ProfileEntry) -> Appearance:
        return self.codec.loads(profile.path.read_text(encoding="utf-8"))
