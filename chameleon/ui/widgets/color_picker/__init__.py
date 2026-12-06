from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QVBoxLayout, QWidget


class ColorPicker(QWidget):
    """A full color picker embedded in the page: spectrum, value slider, RGB/HSV fields and hex entry."""

    color_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.dialog = QColorDialog(self)
        self.dialog.setWindowFlags(Qt.WindowType.Widget)
        self.dialog.setOptions(QColorDialog.ColorDialogOption.NoButtons | QColorDialog.ColorDialogOption.DontUseNativeDialog)
        self.dialog.currentColorChanged.connect(lambda color: self.color_changed.emit(color.name()))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.dialog)

    def set_color(self, color: str) -> None:
        if self.dialog.currentColor().name() == color.lower():
            return
        self.dialog.blockSignals(True)
        self.dialog.setCurrentColor(QColor(color))
        self.dialog.blockSignals(False)
