from dataclasses import dataclass


@dataclass(frozen=True)
class Desktop:
    identifiers: tuple[str, ...]
    session_type: str

    def is_any(self, *names: str) -> bool:
        return any(name in self.identifiers for name in names)

    @property
    def primary(self) -> str:
        return self.identifiers[0] if self.identifiers else "unknown"
