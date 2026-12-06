from PySide6.QtWidgets import QFormLayout, QFrame, QLabel, QVBoxLayout, QWidget


class FormSection(QFrame):
    def __init__(self, title: str, description: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("formSection")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        if description:
            caption = QLabel(description)
            caption.setWordWrap(True)
            caption.setObjectName("sectionCaption")
            layout.addWidget(caption)
        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setHorizontalSpacing(18)
        self.form.setVerticalSpacing(10)
        layout.addLayout(self.form)

    def add_row(self, label: str, field: QWidget) -> None:
        self.form.addRow(label, field)

    def add_wide(self, field: QWidget) -> None:
        self.form.addRow(field)
