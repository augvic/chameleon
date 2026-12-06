from dataclasses import dataclass


@dataclass(frozen=True)
class PortalBackend:
    name: str
    interfaces: tuple[str, ...]
    use_in: tuple[str, ...]
