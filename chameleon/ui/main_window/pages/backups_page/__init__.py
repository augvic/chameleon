from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QWidget

from ....context import UiContext
from ....widgets import FormSection, PageScaffold


class BackupsPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Backups",
            "Chameleon saves your original configuration the first time you apply anything, and a snapshot before every apply.",
        )
        self.context = context
        section = FormSection("Snapshots", "Restoring puts every file and setting Chameleon manages back the way it was in that snapshot.")
        self.backups = QListWidget()
        self.backups.setMinimumHeight(260)
        section.add_wide(self.backups)
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        for label, handler in (("Create snapshot", self.create_snapshot), ("Restore", self.restore), ("Delete", self.delete)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            layout.addWidget(button)
        layout.addStretch(1)
        section.add_wide(holder)
        self.add(section)
        self.finish()
        self.refresh()

    def refresh(self) -> None:
        self.backups.clear()
        for entry in self.context.actions.list_backups.execute():
            prefix = "★ " if entry.is_original else ""
            item = QListWidgetItem(f"{prefix}{entry.label}  —  {entry.created_at.replace('T', ' ')}")
            item.setData(Qt.ItemDataRole.UserRole, entry.identifier)
            self.backups.addItem(item)

    def selected_identifier(self) -> str | None:
        item = self.backups.currentItem()
        return str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def create_snapshot(self) -> None:
        label, accepted = QInputDialog.getText(self, "Create snapshot", "Name:", text="Manual snapshot")
        if accepted:
            self.context.error_reporter.run(self, lambda: self.context.actions.create_backup.execute(label or "Manual snapshot"))
            self.refresh()

    def restore(self) -> None:
        identifier = self.selected_identifier()
        if identifier is None:
            return
        answer = QMessageBox.question(self, "Restore snapshot", "Restore this snapshot? Your current configuration files will be replaced.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.context.error_reporter.run(self, lambda: self.context.actions.restore_backup.execute(identifier), busy=True)
        QMessageBox.information(self, "Chameleon", "Snapshot restored. Some applications need to be restarted to notice.")

    def delete(self) -> None:
        identifier = self.selected_identifier()
        if identifier is None:
            return
        self.context.error_reporter.run(self, lambda: self.context.actions.delete_backup.execute(identifier))
        self.refresh()
