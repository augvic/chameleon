from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from ..color_button import ColorButton


class SwatchRow(QWidget):
    """Preset color swatches. A color picked outside the presets gets its own swatch at the end, so it stays one
    click away after trying a preset."""

    color_chosen = Signal(str)

    def __init__(self, presets: dict[str, str], show_custom: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.buttons: dict[str, QPushButton] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for name, color in presets.items():
            button = self.swatch(name.title())
            button.clicked.connect(lambda _checked=False, chosen=color: self.choose(chosen))
            self.buttons[color.lower()] = button
            layout.addWidget(button)
        self.custom_color = ""
        self.custom_swatch = self.swatch("Your color")
        self.custom_swatch.clicked.connect(lambda _checked=False: self.choose(self.custom_color))
        self.custom_swatch.hide()
        layout.addWidget(self.custom_swatch)
        self.custom = ColorButton()
        self.custom.color_changed.connect(self.choose)
        self.custom.setVisible(show_custom)
        layout.addWidget(self.custom)
        layout.addStretch(1)
        self.current = ""

    def swatch(self, tooltip: str) -> QPushButton:
        button = QPushButton()
        button.setFixedSize(34, 34)
        button.setCheckable(True)
        button.setToolTip(tooltip)
        return button

    def set_current(self, color: str) -> None:
        self.current = color.lower()
        if self.current and self.current not in self.buttons:
            self.custom_color = self.current
            self.custom.set_color(self.current)
        for preset, button in self.buttons.items():
            self.paint(button, preset, preset == self.current)
        self.custom_swatch.setVisible(bool(self.custom_color))
        if self.custom_color:
            self.paint(self.custom_swatch, self.custom_color, self.custom_color == self.current)

    def paint(self, button: QPushButton, color: str, selected: bool) -> None:
        button.setChecked(selected)
        border = "3px solid palette(text)" if selected else "2px solid palette(window)"
        button.setStyleSheet(f"QPushButton {{ background: {color}; border: {border}; border-radius: 17px; }}")

    def choose(self, color: str) -> None:
        self.set_current(color)
        self.color_chosen.emit(color.lower())
