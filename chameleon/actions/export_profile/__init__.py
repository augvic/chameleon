from pathlib import Path

from ...models import Appearance
from ...serialization import AppearanceCodec


class ExportProfile:
    def __init__(self, codec: AppearanceCodec) -> None:
        self.codec = codec

    def execute(self, appearance: Appearance, destination: Path) -> Path:
        target = destination if destination.suffix == ".json" else destination.with_suffix(".json")
        target.write_text(self.codec.dumps(appearance), encoding="utf-8")
        return target
