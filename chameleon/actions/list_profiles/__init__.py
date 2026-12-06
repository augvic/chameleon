import json

from ...configuration import Configuration
from ...models import ProfileEntry


class ListProfiles:
    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def execute(self) -> list[ProfileEntry]:
        entries: list[ProfileEntry] = []
        if not self.configuration.profiles_directory.is_dir():
            return entries
        for path in sorted(self.configuration.profiles_directory.glob("*.json")):
            entries.append(ProfileEntry(self.read_name(path.read_text(encoding="utf-8", errors="replace"), path.stem), path))
        return sorted(entries, key=lambda entry: entry.name.lower())

    def read_name(self, text: str, fallback: str) -> str:
        try:
            document = json.loads(text)
        except json.JSONDecodeError:
            return fallback
        appearance = document.get("appearance") if isinstance(document, dict) else None
        name = appearance.get("name") if isinstance(appearance, dict) else None
        return name if isinstance(name, str) and name else fallback
