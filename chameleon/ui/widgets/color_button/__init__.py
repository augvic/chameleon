from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QPushButton, QWidget


class ColorButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, color: str = "#3584e4", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.color = color
        self.setFixedSize(34, 34)
        self.setToolTip("Custom color…")
        self.clicked.connect(self.choose)
        self.paint()

    def set_color(self, color: str) -> None:
        self.color = color
        self.paint()

    def choose(self) -> None:
        chosen = QColorDialog.getColor(QColor(self.color), self, "Choose a color")
        if chosen.isValid():
            self.set_color(chosen.name())
            self.color_changed.emit(self.color)

    def paint(self) -> None:
        self.setStyleSheet(
            f"QPushButton {{ background: {self.color}; border: 2px dashed palette(mid); border-radius: 17px; }}"
        )
