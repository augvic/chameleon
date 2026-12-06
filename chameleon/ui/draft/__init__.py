import copy

from PySide6.QtCore import QObject, Signal

from ...models import Appearance


class AppearanceDraft(QObject):
    """The appearance being edited: nothing reaches the system until it is applied."""

    changed = Signal()
    replaced = Signal()

    def __init__(self, appearance: Appearance) -> None:
        super().__init__()
        self.appearance = appearance

    def mark_changed(self) -> None:
        self.changed.emit()

    def replace(self, appearance: Appearance) -> None:
        self.appearance = copy.deepcopy(appearance)
        self.replaced.emit()
        self.changed.emit()
