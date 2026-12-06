import logging
from collections.abc import Callable
from typing import TypeVar

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QMessageBox, QWidget

from ...errors import SafeError

logger = logging.getLogger(__name__)
Result = TypeVar("Result")


class ErrorReporter:
    """The UI's single boundary for errors: safe messages are shown, everything else is logged and hidden."""

    def __init__(self, log_location: str) -> None:
        self.log_location = log_location

    def run(self, parent: QWidget, operation: Callable[[], Result], busy: bool = False) -> Result | None:
        if busy:
            QGuiApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            return operation()
        except SafeError as error:
            self.restore_cursor(busy)
            busy = False
            QMessageBox.warning(parent, "Chameleon", error.message)
        except Exception:
            logger.exception("Unexpected error")
            self.restore_cursor(busy)
            busy = False
            QMessageBox.critical(parent, "Chameleon", f"Something went wrong. Details were written to {self.log_location}.")
        finally:
            self.restore_cursor(busy)
        return None

    def restore_cursor(self, busy: bool) -> None:
        if busy:
            QGuiApplication.restoreOverrideCursor()
