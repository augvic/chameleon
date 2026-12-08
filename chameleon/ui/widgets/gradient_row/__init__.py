from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QHBoxLayout, QLabel, QPushButton, QWidget

MAX_COLORS = 10


class GradientRow(QWidget):
    """An ordered list of colors: one makes a solid color, several make a gradient. Click a swatch to change it,
    right-click it to remove it, and use the plus button to add one."""

    colors_changed = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.colors: list[str] = []
        self.layout_row = QHBoxLayout(self)
        self.layout_row.setContentsMargins(0, 0, 0, 0)
        self.layout_row.setSpacing(8)
        self.swatches: list[QPushButton] = []
        self.add_button = QPushButton("+")
        self.add_button.setFixedSize(34, 34)
        self.add_button.setToolTip("Add a color")
        self.add_button.clicked.connect(self.add_color)
        self.empty_label = QLabel("Unchanged")
        self.empty_label.setObjectName("sectionCaption")
        self.layout_row.addWidget(self.empty_label)
        self.layout_row.addWidget(self.add_button)
        self.layout_row.addStretch(1)

    def set_colors(self, colors: list[str]) -> None:
        self.colors = list(colors)
        for swatch in self.swatches:
            self.layout_row.removeWidget(swatch)
            swatch.deleteLater()
        self.swatches = []
        for index, color in enumerate(self.colors):
            swatch = self.swatch(index, color)
            self.layout_row.insertWidget(index, swatch)
            self.swatches.append(swatch)
        self.empty_label.setVisible(not self.colors)
        self.add_button.setEnabled(len(self.colors) < MAX_COLORS)

    def swatch(self, index: int, color: str) -> QPushButton:
        button = QPushButton()
        button.setFixedSize(34, 34)
        button.setToolTip("Click to change, right-click to remove")
        button.setStyleSheet(f"QPushButton {{ background: {self.css(color)}; border: 2px solid palette(mid); border-radius: 17px; }}")
        button.clicked.connect(lambda _checked=False, position=index: self.edit_color(position))
        button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        button.customContextMenuRequested.connect(lambda _point, position=index: self.remove_color(position))
        return button

    def add_color(self) -> None:
        chosen = self.ask(self.colors[-1] if self.colors else "#3584e4")
        if chosen:
            self.publish([*self.colors, chosen])

    def edit_color(self, index: int) -> None:
        chosen = self.ask(self.colors[index])
        if chosen:
            self.publish([*self.colors[:index], chosen, *self.colors[index + 1 :]])

    def remove_color(self, index: int) -> None:
        self.publish([*self.colors[:index], *self.colors[index + 1 :]])

    def publish(self, colors: list[str]) -> None:
        self.set_colors(colors)
        self.colors_changed.emit(list(colors))

    def ask(self, current: str) -> str:
        chosen = QColorDialog.getColor(self.to_qcolor(current), self, "Choose a border color", QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if not chosen.isValid():
            return ""
        alpha = chosen.alpha()
        return chosen.name() if alpha == 255 else f"{chosen.name()}{alpha:02x}"

    def to_qcolor(self, color: str) -> QColor:
        qcolor = QColor(color[:7])
        if len(color) == 9:
            qcolor.setAlpha(int(color[7:], 16))
        return qcolor

    def css(self, color: str) -> str:
        qcolor = self.to_qcolor(color)
        return f"rgba({qcolor.red()}, {qcolor.green()}, {qcolor.blue()}, {qcolor.alpha()})"
