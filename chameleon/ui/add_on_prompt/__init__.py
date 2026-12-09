import logging
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QMessageBox, QProgressBar, QVBoxLayout, QWidget

from ...actions import InstallAddOns
from ...catalog import AddOns
from ...models import AddOn, BackendResult
from ...preferences import Preferences

logger = logging.getLogger(__name__)
POLL_MILLISECONDS = 200


class AddOnPrompt:
    """Offers, when Chameleon opens, to install the add-ons it could do more with and that are missing. The user
    picks which; "Don't ask again" stops offering those left out. Installing runs in the background, as the system
    and GNOME ask their own questions (the password, each extension), and ends with what came of each."""

    def __init__(self, add_ons: AddOns, install_add_ons: InstallAddOns, preferences: Preferences) -> None:
        self.add_ons = add_ons
        self.install_add_ons = install_add_ons
        self.preferences = preferences
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.poll = QTimer()
        self.poll.setInterval(POLL_MILLISECONDS)
        self.poll.timeout.connect(self.check)
        self.installing: Future[list[BackendResult]] | None = None
        self.progress: QDialog | None = None
        self.parent: QWidget | None = None

    def offer(self, parent: QWidget) -> None:
        declined = self.preferences.declined_add_ons()
        try:
            missing = [add_on for add_on in self.add_ons.missing() if add_on.key not in declined]
        except Exception:
            logger.exception("Could not look for missing add-ons")
            return
        if not missing:
            return
        dialog, choices, remember = self.dialog(parent, missing)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen = [add_on for add_on, box in choices if box.isChecked()] if accepted else []
        if remember.isChecked():
            self.preferences.decline_add_ons([add_on.key for add_on in missing if add_on not in chosen])
        if chosen:
            self.install(parent, chosen)

    def dialog(self, parent: QWidget, missing: list[AddOn]) -> tuple[QDialog, list[tuple[AddOn, QCheckBox]], QCheckBox]:
        dialog = QDialog(parent)
        dialog.setWindowTitle("Add-ons for Chameleon")
        layout = QVBoxLayout(dialog)
        intro = QLabel("Chameleon can do more with these, which are not installed. Install them?")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        choices: list[tuple[AddOn, QCheckBox]] = []
        for add_on in missing:
            box = QCheckBox(f"{add_on.name} — {add_on.purpose}")
            box.setChecked(True)
            layout.addWidget(box)
            choices.append((add_on, box))
        note = QLabel("Packages ask for the administrator password once; GNOME asks before installing each extension.")
        note.setWordWrap(True)
        note.setObjectName("sectionCaption")
        layout.addWidget(note)
        remember = QCheckBox("Don't ask again about the ones not installed")
        layout.addWidget(remember)
        buttons = QDialogButtonBox()
        buttons.addButton("Install", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Not now", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.setMinimumWidth(480)
        return dialog, choices, remember

    def install(self, parent: QWidget, chosen: list[AddOn]) -> None:
        self.parent = parent
        progress = QDialog(parent)
        progress.setWindowTitle("Add-ons for Chameleon")
        column = QVBoxLayout(progress)
        column.addWidget(QLabel("Installing " + ", ".join(add_on.name for add_on in chosen) + "…"))
        bar = QProgressBar()
        bar.setRange(0, 0)
        column.addWidget(bar)
        progress.setMinimumWidth(380)
        progress.show()
        self.progress = progress
        self.installing = self.worker.submit(self.install_add_ons.execute, chosen)
        self.poll.start()

    def check(self) -> None:
        if self.installing is None or not self.installing.done():
            return
        self.poll.stop()
        if self.progress is not None:
            self.progress.close()
            self.progress = None
        try:
            results = self.installing.result()
        except Exception:
            logger.exception("Installing add-ons failed")
            results = []
        self.installing = None
        self.report(results)

    def report(self, results: list[BackendResult]) -> None:
        if not results:
            QMessageBox.warning(self.parent, "Add-ons for Chameleon", "The add-ons could not be installed.")
            return
        lines = [f"✓  {result.label}" if result.succeeded else f"✗  {result.label}: {result.message}" for result in results]
        footer = "\n\nApply your look again to use what was installed." if any(result.succeeded for result in results) else ""
        QMessageBox.information(self.parent, "Add-ons for Chameleon", "\n".join(lines) + footer)
