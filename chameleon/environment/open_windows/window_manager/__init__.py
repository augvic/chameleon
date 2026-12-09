from typing import Protocol

from ....models import AppRelaunch, OpenWindow


class WindowManager(Protocol):
    """What Chameleon needs from a desktop to close apps and open them again where they were."""

    def is_available(self) -> bool: ...

    def windows(self) -> list[OpenWindow]: ...

    def close(self, apps: list[str]) -> None: ...

    def reopen(self, relaunches: list[AppRelaunch]) -> None: ...
