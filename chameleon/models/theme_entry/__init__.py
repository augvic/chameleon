from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ThemeEntry:
    name: str
    path: Path
    capabilities: frozenset[str] = field(default_factory=frozenset)

    def supports(self, capability: str) -> bool:
        return capability in self.capabilities
