from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from .....catalog.cursor_themes import PREVIEW_CURSORS
from ....context import UiContext
from ....widgets import ChoiceCombo, CursorStrip, FormSection, PageScaffold


class CursorsPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__("Cursors", "Pointer theme and size for GTK, Qt, X11/XWayland, Hyprland and KDE.")
        self.context = context
        section = FormSection("Cursor theme")
        self.themes = QListWidget()
        self.themes.setIconSize(QSize(32, 32))
        self.themes.setMinimumHeight(220)
        self.themes.currentItemChanged.connect(self.choose_theme)
        section.add_wide(self.themes)
        self.size_combo = ChoiceCombo()
        self.size_combo.value_changed.connect(self.choose_size)
        section.add_row("Size", self.size_combo)
        self.strip = CursorStrip(context.pixmap_factory, 72)
        section.add_wide(self.strip)
        self.add(section)
        self.finish()
        self.populate()
        self.refresh()

    def populate(self) -> None:
        self.themes.blockSignals(True)
        self.themes.clear()
        cursor_themes = self.context.catalog.cursor_themes
        for entry in cursor_themes.available():
            item = QListWidgetItem(entry.name)
            item.setData(Qt.ItemDataRole.UserRole, entry.name)
            path = cursor_themes.cursor_file(entry.name, PREVIEW_CURSORS[0])
            image = self.context.catalog.cursor_themes.xcursor_reader.best_image(path, 32) if path else None
            if image is not None:
                item.setIcon(QIcon(self.context.pixmap_factory.cursor(image)))
            self.themes.addItem(item)
        self.themes.blockSignals(False)

    def refresh(self) -> None:
        cursors = self.context.draft.appearance.cursors
        self.themes.blockSignals(True)
        for row in range(self.themes.count()):
            item = self.themes.item(row)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == cursors.theme:
                self.themes.setCurrentRow(row)
        self.themes.blockSignals(False)
        self.refresh_sizes()

    def refresh_sizes(self) -> None:
        cursors = self.context.draft.appearance.cursors
        sizes = self.context.catalog.cursor_themes.sizes(cursors.theme) if cursors.theme else [24, 32, 48]
        if cursors.size not in sizes:
            sizes = sorted(set(sizes) | {cursors.size})
        self.size_combo.set_choices([(f"{size} px", str(size)) for size in sizes])
        self.size_combo.set_value(str(cursors.size))
        self.strip.set_images(self.context.catalog.cursor_themes.preview_images(cursors.theme, cursors.size) if cursors.theme else [])

    def choose_theme(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        self.context.draft.appearance.cursors.theme = str(current.data(Qt.ItemDataRole.UserRole))
        self.refresh_sizes()
        self.context.draft.mark_changed()

    def choose_size(self, value: str) -> None:
        if value.isdigit():
            self.context.draft.appearance.cursors.size = int(value)
            self.refresh_sizes()
            self.context.draft.mark_changed()
