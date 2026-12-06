from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ....models import CursorImage
from ...pixmap_factory import PixmapFactory


class CursorStrip(QWidget):
    def __init__(self, pixmap_factory: PixmapFactory, cell: int = 56, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pixmap_factory = pixmap_factory
        self.cell = cell
        self.strip = QHBoxLayout(self)
        self.strip.setContentsMargins(0, 0, 0, 0)
        self.strip.setSpacing(6)

    def set_images(self, images: list[CursorImage]) -> None:
        while self.strip.count():
            item = self.strip.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        if not images:
            self.strip.addWidget(QLabel("No preview available"))
        for image in images:
            label = QLabel()
            label.setFixedSize(self.cell, self.cell)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setPixmap(self.pixmap_factory.cursor(image))
            self.strip.addWidget(label)
        self.strip.addStretch(1)
