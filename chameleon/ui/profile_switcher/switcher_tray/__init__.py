from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ....models import ProfileEntry

SYMBOL_PATH = Path(__file__).with_name("tray-icon.svg")
SYMBOL_SIZES = (16, 22, 24, 32, 48)
LIGHT_INK = "#f2f2f2"
DARK_INK = "#2e3436"
ProfilesProvider = Callable[[], list[ProfileEntry]]
CurrentProvider = Callable[[], str]


class SwitcherTray(QSystemTrayIcon):
    """The resident switcher's icon in the system tray: a click opens Chameleon, and the menu switches profiles."""

    def __init__(
        self,
        profiles: ProfilesProvider,
        current: CurrentProvider,
        open_chameleon: Callable[[], None],
        show_switcher: Callable[[], None],
        switch_to: Callable[[ProfileEntry], None],
        quit_switcher: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setToolTip("Chameleon")
        self.symbol = SYMBOL_PATH.read_text(encoding="utf-8")
        self.profiles = profiles
        self.current = current
        self.switch_to = switch_to
        self.menu = QMenu()
        self.menu.addAction("Open Chameleon").triggered.connect(open_chameleon)
        self.menu.addAction("Switch profile…").triggered.connect(show_switcher)
        self.profiles_menu = self.menu.addMenu("Profiles")
        self.profiles_menu.aboutToShow.connect(self.fill_profiles)
        self.menu.addSeparator()
        self.menu.addAction("Quit").triggered.connect(quit_switcher)
        self.setContextMenu(self.menu)
        self.activated.connect(lambda reason: open_chameleon() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)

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

    def fill_profiles(self) -> None:
        """Rebuilt each time it opens, so profiles saved meanwhile in Chameleon show up."""
        self.profiles_menu.clear()
        entries = self.profiles()
        if not entries:
            placeholder = self.profiles_menu.addAction("No saved profiles yet")
            placeholder.setEnabled(False)
            return
        current = self.current()
        for entry in entries:
            action = QAction(entry.name, self.profiles_menu)
            action.setCheckable(True)
            action.setChecked(str(entry.path) == current)
            action.triggered.connect(lambda _checked=False, chosen=entry: self.switch_to(chosen))
            self.profiles_menu.addAction(action)
