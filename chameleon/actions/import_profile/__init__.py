from pathlib import Path

from ...errors import SafeError
from ...models import ProfileEntry
from ...serialization import AppearanceCodec
from ..save_profile import SaveProfile


class ImportProfile:
    def __init__(self, codec: AppearanceCodec, save_profile: SaveProfile) -> None:
        self.codec = codec
        self.save_profile = save_profile

    def execute(self, source: Path) -> ProfileEntry:
        try:
            text = source.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise SafeError(f"Could not read {source.name}.") from error
        appearance = self.codec.loads(text)
        if not appearance.name.strip() or appearance.name == "Untitled":
            appearance.name = source.stem
        return self.save_profile.execute(appearance)
