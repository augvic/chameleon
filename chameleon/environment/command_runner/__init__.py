from typing import Protocol

from ...models import CommandResult


class CommandRunner(Protocol):
    def exists(self, program: str) -> bool: ...

    def run(
        self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None
    ) -> CommandResult: ...

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None: ...
