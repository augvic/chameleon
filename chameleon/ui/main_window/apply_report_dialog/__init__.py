from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ....models import ApplyReport


class ApplyReportDialog(QDialog):
    """What Apply did, target by target, in a window large enough to read and free to resize."""

    def __init__(self, report: ApplyReport, notice: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        failures = report.failures
        self.setWindowTitle("Appearance applied")
        self.setMinimumSize(560, 440)
        self.resize(680, 560)
        self.setSizeGripEnabled(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(12)
        heading = QLabel("Appearance applied." if not failures else f"Appearance applied, but {len(failures)} target(s) failed.")
        heading.setObjectName("sectionTitle")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        body = QLabel(notice)
        body.setWordWrap(True)
        layout.addWidget(body)
        targets = QListWidget()
        targets.setWordWrap(True)
        targets.setObjectName("reportList")
        for result in report.results:
            mark = "✔" if result.succeeded else "✘"
            text = f"{mark}  {result.label}" + (f"\n     {result.message}" if result.message else "")
            targets.addItem(QListWidgetItem(text))
        layout.addWidget(targets, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
