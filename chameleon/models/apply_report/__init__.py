from dataclasses import dataclass, field


@dataclass(frozen=True)
class BackendResult:
    target: str
    label: str
    succeeded: bool
    message: str = ""


@dataclass
class ApplyReport:
    results: list[BackendResult] = field(default_factory=list)
    backup_identifier: str = ""

    @property
    def failures(self) -> list[BackendResult]:
        return [result for result in self.results if not result.succeeded]
