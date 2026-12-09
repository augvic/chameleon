from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from ...actions import ReopenApps
from ...models import Appearance, AppRelaunch
from ...preferences import Preferences
from ...synchronization import Synchronization

# The answer "Not now" gives: apply, leaving the apps as they are. Rejecting (the close button, Escape) cancels.
NOT_NOW = 2


class ReopenPrompt:
    """Asks before a new look closes and reopens the apps that only show it once they start again, unless the user
    already chose to always or never do it. Apps running in the background, with nothing open, are restarted without
    asking (unless the user chose never to). Closing the question (its close button or Escape) cancels the change."""

    def __init__(self, reopen_apps: ReopenApps, preferences: Preferences, synchronization: Synchronization) -> None:
        self.reopen_apps = reopen_apps
        self.preferences = preferences
        self.synchronization = synchronization

    def look(self, appearance: Appearance) -> tuple[str, ...]:
        """What open apps would show differently: the scheme, the icons and the accent, and what the scheme holds (the
        GTK and Qt themes made from it are named after its colors and opacity), so editing the scheme in use counts."""
        toolkits = self.synchronization.toolkits(appearance)
        return (
            appearance.themes.color_scheme, appearance.icons.theme, appearance.colors.accent.lower(), toolkits.gtk_scheme_theme, toolkits.kvantum_theme,
        )

    def choose(self, parent: QWidget | None, before_asking: Callable[[], None] | None = None) -> list[AppRelaunch] | None:
        """The apps to close and reopen, or None when the user closed the question to cancel the change; before_asking
        runs only when a question is about to show."""
        choice = self.preferences.reopen_apps()
        if choice == "never":
            return []
        relaunches = self.reopen_apps.candidates()
        shown = [relaunch for relaunch in relaunches if not relaunch.background]
        if not shown or choice == "always":
            return relaunches
        if before_asking is not None:
            before_asking()
        dialog = self.dialog(parent, shown)
        answer = dialog.exec()
        if answer not in (QDialog.DialogCode.Accepted, NOT_NOW):
            return None
        accepted = answer == QDialog.DialogCode.Accepted
        remember = dialog.findChild(QCheckBox)
        if remember is not None and remember.isChecked():
            self.preferences.set_reopen_apps("always" if accepted else "never")
        return relaunches if accepted else [relaunch for relaunch in relaunches if relaunch.background]

    def dialog(self, parent: QWidget | None, relaunches: list[AppRelaunch]) -> QDialog:
        dialog = QDialog(parent)
        dialog.setWindowTitle("Reopen apps")
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        layout = QVBoxLayout(dialog)
        intro = QLabel("These open apps show the new look only once they start again. Chameleon can close them and open them again where they were:")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        names = QLabel("\n".join(f"•  {name}" for name in sorted({relaunch.name for relaunch in relaunches}, key=str.lower)))
        layout.addWidget(names)
        note = QLabel("They are closed at once, so save any unsaved work in them first. Apps that do not restore what they showed open on their start page.")
        note.setWordWrap(True)
        note.setObjectName("sectionCaption")
        layout.addWidget(note)
        layout.addWidget(QCheckBox("Don't ask again"))
        buttons = QDialogButtonBox()
        buttons.addButton("Reopen apps", QDialogButtonBox.ButtonRole.AcceptRole)
        not_now = buttons.addButton("Not now", QDialogButtonBox.ButtonRole.ActionRole)
        not_now.clicked.connect(lambda: dialog.done(NOT_NOW))
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.setMinimumWidth(460)
        return dialog
