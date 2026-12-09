from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QWidget

from .....models import ColorSchemeEntry
from ....context import UiContext
from ....widgets import FormSection, PageScaffold
from .custom_scheme_editor import CustomSchemeEditor

SWATCH = QSize(44, 30)
KIND_LABELS = {"custom": "Custom", "kvantum": "Kvantum", "adwaita": "GNOME"}


class ColorSchemesPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Color Schemes",
            "One color scheme for the whole desktop: GTK and Qt apps, the shell and the login screen. Chameleon works out "
            "whether it is light or dark and sets up the themes, icons and styles behind it.",
        )
        self.context = context
        self.entries: dict[str, ColorSchemeEntry] = {}
        self.build_custom_section()
        self.build_list_section()
        self.finish()
        self.refresh()

    def build_custom_section(self) -> None:
        section = FormSection("Create custom scheme", "Design your own scheme from four colors, starting from any scheme in the list.")
        create = QPushButton("Create custom scheme…")
        create.clicked.connect(lambda: self.open_editor(None))
        section.add_wide(self.row(create))
        self.add(section)

    def build_list_section(self) -> None:
        section = FormSection("Color schemes", "Editing a scheme you did not create saves your changes as a new custom scheme.")
        self.schemes = QListWidget()
        self.schemes.setIconSize(SWATCH)
        self.schemes.setMinimumHeight(340)
        self.schemes.currentItemChanged.connect(self.choose)
        self.schemes.itemDoubleClicked.connect(lambda _item: self.edit_scheme())
        section.add_wide(self.schemes)
        self.edit_button = QPushButton("Edit…")
        self.edit_button.clicked.connect(self.edit_scheme)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_scheme)
        section.add_wide(self.row(self.edit_button, self.delete_button))
        self.platform_notice = QLabel()
        self.platform_notice.setWordWrap(True)
        self.platform_notice.setObjectName("notice")
        section.add_wide(self.platform_notice)
        self.add(section)

    def row(self, *buttons: QPushButton) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        for button in buttons:
            layout.addWidget(button)
        layout.addStretch(1)
        return holder

    def refresh(self) -> None:
        current = self.context.catalog.color_schemes.find(self.context.draft.appearance.themes.color_scheme).identifier
        self.schemes.blockSignals(True)
        self.schemes.clear()
        self.entries = {}
        for entry in self.context.catalog.color_schemes.available():
            self.entries[entry.identifier] = entry
            item = QListWidgetItem(self.swatch(entry), self.label(entry))
            item.setData(Qt.ItemDataRole.UserRole, entry.identifier)
            self.schemes.addItem(item)
            if entry.identifier == current:
                self.schemes.setCurrentItem(item)
        self.schemes.blockSignals(False)
        self.update_buttons()
        self.refresh_platform_notice()

    def label(self, entry: ColorSchemeEntry) -> str:
        details = [KIND_LABELS[entry.kind]] if entry.kind in KIND_LABELS else []
        details.append("dark" if entry.dark else "light")
        return f"{entry.name}   ·   {', '.join(details)}"

    def swatch(self, entry: ColorSchemeEntry) -> QIcon:
        """The scheme at a glance: its window, with a header bar, a surface and a line of text."""
        colors = entry.colors
        pixmap = QPixmap(SWATCH)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(self.context.color_math.mix(colors.background, colors.text, 0.3)))
        painter.setBrush(QColor(colors.background))
        painter.drawRoundedRect(QRect(0, 0, SWATCH.width() - 1, SWATCH.height() - 1), 4, 4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.header))
        painter.drawRect(QRect(1, 1, SWATCH.width() - 3, 8))
        painter.setBrush(QColor(colors.surface))
        painter.drawRect(QRect(6, 13, SWATCH.width() - 13, SWATCH.height() - 18))
        painter.setBrush(QColor(colors.text))
        painter.drawRect(QRect(10, 18, SWATCH.width() - 26, 3))
        painter.setBrush(QColor(self.context.draft.appearance.colors.accent))
        painter.drawEllipse(QRect(SWATCH.width() - 12, 2, 6, 6))
        painter.end()
        return QIcon(pixmap)

    def refresh_platform_notice(self) -> None:
        wanted = self.context.synchronization.toolkits(self.context.draft.appearance).qt_platform_theme
        running = self.context.configuration.session_qt_platform_theme
        self.platform_notice.setVisible(wanted != running)
        self.platform_notice.setText("Qt apps follow the scheme after you apply and then log out and back in once.")

    def selected(self) -> ColorSchemeEntry | None:
        item = self.schemes.currentItem()
        return None if item is None else self.entries.get(str(item.data(Qt.ItemDataRole.UserRole)))

    def update_buttons(self) -> None:
        entry = self.selected()
        self.edit_button.setEnabled(entry is not None)
        self.delete_button.setEnabled(entry is not None and entry.is_custom)

    def choose(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        self.update_buttons()
        if current is None:
            return
        self.context.draft.appearance.themes.color_scheme = str(current.data(Qt.ItemDataRole.UserRole))
        self.context.draft.mark_changed()

    def edit_scheme(self) -> None:
        entry = self.selected()
        if entry is not None:
            self.open_editor(entry)

    def open_editor(self, entry: ColorSchemeEntry | None) -> None:
        """Custom schemes are edited in place; any other scheme is the starting point of a new custom one."""
        existing = entry.colors if entry is not None and entry.is_custom else None
        editor = CustomSchemeEditor(self.context, existing, entry if existing is None else None, self)
        if not editor.exec() or editor.saved is None:
            return
        self.context.draft.appearance.themes.color_scheme = editor.saved.identifier
        self.refresh()
        self.context.draft.mark_changed()

    def delete_scheme(self) -> None:
        entry = self.selected()
        if entry is None or not entry.is_custom:
            return
        answer = QMessageBox.question(self, "Delete color scheme", f"Delete the color scheme “{entry.name}”?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        themes = self.context.draft.appearance.themes
        if themes.color_scheme == entry.identifier:
            themes.color_scheme = "adwaita:dark" if entry.dark else "adwaita:light"
        self.context.error_reporter.run(self, lambda: self.context.actions.delete_custom_scheme.execute(entry.colors))
        self.refresh()
        self.context.draft.mark_changed()
