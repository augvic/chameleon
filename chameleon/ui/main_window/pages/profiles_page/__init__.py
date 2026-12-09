from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QWidget,
)

from .....models import ProfileEntry, QuickSwitch
from ....context import UiContext
from ....widgets import ChoiceCombo, FormSection, PageScaffold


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
        self.build_quick_switch()
        if self.context.display_manager.supports_appearance:
            self.build_login_screen_permission()
        self.build_reopen_apps()
        self.finish()
        self.refresh()

    def build_quick_switch(self) -> None:
        section = FormSection(
            "Quick switch",
            "A keyboard shortcut shows your profiles on screen, starting on the one in use. Press it again to move to the "
            "next one; letting go of the keys, Enter or a click switches to it with a smooth transition. Esc cancels.",
        )
        quick_switch = self.context.preferences.quick_switch()
        self.quick_enabled = QCheckBox("Enable the profile switcher shortcut")
        self.quick_enabled.setChecked(quick_switch.enabled)
        section.add_wide(self.quick_enabled)
        self.shortcut = QKeySequenceEdit(QKeySequence(quick_switch.shortcut))
        self.shortcut.setMaximumSequenceLength(1)
        section.add_row("Shortcut", self.shortcut)
        section.add_wide(self.buttons(("Save shortcut", self.save_shortcut), ("Try the switcher", self.try_switcher)))
        self.shortcut_status = QLabel()
        self.shortcut_status.setWordWrap(True)
        self.shortcut_status.setObjectName("sectionCaption")
        section.add_wide(self.shortcut_status)
        self.add(section)

    def build_reopen_apps(self) -> None:
        section = FormSection(
            "Open apps",
            "Some apps only show a new color scheme or icon theme once they start again. Chameleon can close them and open "
            "them again where they were whenever the look changes.",
        )
        self.reopen_apps = ChoiceCombo()
        self.reopen_apps.set_choices([("Ask each time", "ask"), ("Always reopen them", "always"), ("Never reopen them", "never")])
        self.reopen_apps.set_value(self.context.preferences.reopen_apps())
        self.reopen_apps.value_changed.connect(self.context.preferences.set_reopen_apps)
        section.add_row("Reopen apps", self.reopen_apps)
        self.add(section)

    def build_login_screen_permission(self) -> None:
        section = FormSection(
            "Login screen",
            "Applying a look or switching profiles also updates the login screen, which needs your administrator password.",
        )
        self.unattended = QCheckBox("Update the login screen without asking for the password")
        self.unattended.setChecked(self.context.actions.allow_unattended_login_screen.is_allowed())
        self.unattended.toggled.connect(self.set_unattended)
        section.add_wide(self.unattended)
        caption = QLabel(
            "Asks for the administrator password once. From then on, the login screen follows your looks right away, "
            "even from the profile switcher. Only your account gets this permission, and only for the login screen's "
            "background, cursor and accent color."
        )
        caption.setWordWrap(True)
        caption.setObjectName("sectionCaption")
        section.add_wide(caption)
        self.add(section)

    def set_unattended(self, allowed: bool) -> None:
        action = self.context.actions.allow_unattended_login_screen
        done = self.context.error_reporter.run(self, lambda: action.execute(allowed), busy=True)
        if done is None:
            self.unattended.blockSignals(True)
            self.unattended.setChecked(action.is_allowed())
            self.unattended.blockSignals(False)

    def save_shortcut(self) -> None:
        sequence = self.shortcut.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        quick_switch = QuickSwitch(enabled=self.quick_enabled.isChecked(), shortcut=sequence or QuickSwitch().shortcut)
        registered = self.context.error_reporter.run(self, lambda: self.context.actions.register_switch_shortcut.execute(quick_switch))
        if registered is None:
            return
        if not quick_switch.enabled:
            self.shortcut_status.setText("The shortcut is off.")
        elif registered:
            note = " KDE Plasma picks it up after you log out and back in." if "KDE Plasma" in registered else ""
            self.shortcut_status.setText(f"{quick_switch.shortcut} now opens the switcher in {', '.join(registered)}.{note}")
        else:
            self.shortcut_status.setText("No supported desktop was found to hold the shortcut.")

    def try_switcher(self) -> None:
        self.context.command_runner.spawn([*self.context.configuration.launch_command, "--switch-profile"])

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
            self.context.preferences.set_current_profile(profile.path)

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
