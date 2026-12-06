from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QWidget

from .....models import ProfileEntry
from ....context import UiContext
from ....widgets import FormSection, PageScaffold


class ProfilesPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__("Profiles", "Save whole looks, switch between them, and share them as JSON files.")
        self.context = context
        current = FormSection("Current look")
        self.name = QLineEdit()
        self.name.textEdited.connect(self.rename)
        current.add_row("Name", self.name)
        current.add_wide(self.buttons(("Save as profile", self.save), ("Export JSON…", self.export)))
        self.add(current)

        saved = FormSection("Saved profiles")
        self.profiles = QListWidget()
        self.profiles.setMinimumHeight(220)
        self.profiles.itemDoubleClicked.connect(lambda _item: self.load())
        saved.add_wide(self.profiles)
        saved.add_wide(self.buttons(("Load", self.load), ("Delete", self.delete), ("Import JSON…", self.import_file)))
        self.add(saved)
        self.finish()
        self.refresh()

    def buttons(self, *specifications: tuple[str, Callable[[], None]]) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        for label, handler in specifications:
            button = QPushButton(label)
            button.clicked.connect(handler)
            layout.addWidget(button)
        layout.addStretch(1)
        return holder

    def refresh(self) -> None:
        self.name.setText(self.context.draft.appearance.name)
        self.profiles.clear()
        for entry in self.context.actions.list_profiles.execute():
            item = QListWidgetItem(entry.name)
            item.setData(Qt.ItemDataRole.UserRole, str(entry.path))
            self.profiles.addItem(item)

    def selected(self) -> ProfileEntry | None:
        item = self.profiles.currentItem()
        if item is None:
            return None
        return ProfileEntry(item.text(), Path(str(item.data(Qt.ItemDataRole.UserRole))))

    def rename(self, text: str) -> None:
        self.context.draft.appearance.name = text

    def save(self) -> None:
        if self.context.error_reporter.run(self, lambda: self.context.actions.save_profile.execute(self.context.draft.appearance)):
            self.refresh()

    def load(self) -> None:
        profile = self.selected()
        if profile is None:
            return
        appearance = self.context.error_reporter.run(self, lambda: self.context.actions.load_profile.execute(profile))
        if appearance is not None:
            self.context.draft.replace(appearance)

    def delete(self) -> None:
        profile = self.selected()
        if profile is None:
            return
        answer = QMessageBox.question(self, "Delete profile", f"Delete the profile “{profile.name}”?")
        if answer == QMessageBox.StandardButton.Yes:
            self.context.error_reporter.run(self, lambda: self.context.actions.delete_profile.execute(profile))
            self.refresh()

    def export(self) -> None:
        suggested = str(Path.home() / f"{self.context.draft.appearance.name or 'chameleon-profile'}.json")
        path, _filter = QFileDialog.getSaveFileName(self, "Export profile", suggested, "Chameleon profile (*.json)")
        if path:
            self.context.error_reporter.run(self, lambda: self.context.actions.export_profile.execute(self.context.draft.appearance, Path(path)))

    def import_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Import profile", str(Path.home()), "Chameleon profile (*.json)")
        if not path:
            return
        imported = self.context.error_reporter.run(self, lambda: self.context.actions.import_profile.execute(Path(path)))
        if imported is not None:
            self.refresh()
