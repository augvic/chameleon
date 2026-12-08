from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QScreen
from PySide6.QtWidgets import QWidget


class ScreenVeil(QWidget):
    """A see-through black layer over one monitor, for desktops whose screen cannot be faded through its gamma."""

    def __init__(self, screen: QScreen) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("Chameleon transition")
        self.setScreen(screen)
        # The fixed size keeps tiling window managers from arranging the layer like an ordinary window.
        self.setFixedSize(screen.geometry().size())
        self.move(screen.geometry().topLeft())
        self.level = 0.0

    def set_level(self, level: float) -> None:
        self.level = level
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), QColor(0, 0, 0, round(255 * self.level)))
