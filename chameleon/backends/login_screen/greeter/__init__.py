from typing import Protocol

from ....models import Appearance, LoginScreenChanges


class Greeter(Protocol):
    """One login screen program: what it needs so it shows the user's cursor and accent color."""

    def add(self, changes: LoginScreenChanges, appearance: Appearance) -> None: ...
