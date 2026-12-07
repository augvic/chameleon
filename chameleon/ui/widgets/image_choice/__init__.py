from pathlib import Path

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ...thumbnailer import Thumbnailer

PREVIEW_SIZE = QSize(224, 126)
IMAGE_FILTER = "Images (*.jpg *.jpeg *.png *.webp *.jxl *.svg *.bmp)"


class ImageChoice(QWidget):
    """A preview of the image in use, a button to pick another, and optionally 'Same as desktop'."""

    image_chosen = Signal(str)
    same_toggled = Signal(bool)

    def __init__(self, thumbnailer: Thumbnailer, with_same_option: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.thumbnailer = thumbnailer
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        self.preview = QLabel()
        self.preview.setFixedSize(PREVIEW_SIZE)
        self.preview.setObjectName("wallpaperPreview")
        layout.addWidget(self.preview)
        column = QVBoxLayout()
        self.same = QCheckBox("Same as desktop")
        self.same.setVisible(with_same_option)
        self.same.toggled.connect(self.toggle_same)
        column.addWidget(self.same)
        self.name = QLabel()
        self.name.setObjectName("sectionCaption")
        self.name.setWordWrap(True)
        column.addWidget(self.name)
        self.choose = QPushButton("Choose image…")
        self.choose.clicked.connect(self.pick_file)
        column.addWidget(self.choose)
        column.addStretch(1)
        layout.addLayout(column, 1)

    def show_image(self, path: str, same: bool = False) -> None:
        self.same.blockSignals(True)
        self.same.setChecked(same)
        self.same.blockSignals(False)
        self.choose.setEnabled(not same)
        self.name.setText(Path(path).name if path else "No image set")
        if path and Path(path).is_file():
            self.preview.setPixmap(self.thumbnailer.thumbnail(Path(path), PREVIEW_SIZE))
        else:
            self.preview.clear()

    def pick_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Choose an image", str(Path.home() / "Pictures"), IMAGE_FILTER)
        if path:
            self.image_chosen.emit(path)

    def toggle_same(self, checked: bool) -> None:
        self.choose.setEnabled(not checked)
        self.same_toggled.emit(checked)
