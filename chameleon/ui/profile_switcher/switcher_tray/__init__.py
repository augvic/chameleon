from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QCursor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .status_notifier import StatusNotifier

SYMBOL_PATH = Path(__file__).with_name("tray-icon.svg")
SYMBOL_SIZES = (16, 22, 24, 32, 48)
LIGHT_INK = "#f2f2f2"
DARK_INK = "#2e3436"


class SwitcherTray(QSystemTrayIcon):
    """The resident switcher's menu, available from either mouse button."""

    def __init__(
        self,
        open_chameleon: Callable[[], None],
        show_switcher: Callable[[], None],
        quit_switcher: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setToolTip("Chameleon")
        self.symbol = SYMBOL_PATH.read_text(encoding="utf-8")
        self.menu = QMenu()
        self.menu.addAction("Open Chameleon").triggered.connect(open_chameleon)
        self.menu.addAction("Switch profile…").triggered.connect(show_switcher)
        self.menu.addSeparator()
        self.menu.addAction("Quit").triggered.connect(quit_switcher)
        self.setContextMenu(self.menu)
        self.activated.connect(self.on_activated)
        self.notifier = StatusNotifier(self.menu, self)

    def show(self) -> None:
        if not self.notifier.register():
            super().show()

    def on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.menu.popup(QCursor.pos())

    def set_panel_dark(self, dark: bool) -> None:
        """A single-color chameleon, like the other symbolic icons in the panel: light ink on dark panels."""
        renderer = QSvgRenderer(QByteArray(self.symbol.replace("currentColor", LIGHT_INK if dark else DARK_INK).encode("utf-8")))
        icon = QIcon()
        for size in SYMBOL_SIZES:
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter, QRectF(0, 0, size, size))
            painter.end()
            icon.addPixmap(pixmap)
        self.setIcon(icon)
        self.notifier.set_icon(icon)
