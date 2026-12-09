from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget


class PageScaffold(QScrollArea):
    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("page")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        self.column = QVBoxLayout(body)
        self.column.setContentsMargins(24, 20, 24, 24)
        self.column.setSpacing(14)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        caption = QLabel(subtitle)
        caption.setWordWrap(True)
        caption.setObjectName("pageCaption")
        self.column.addWidget(heading)
        self.column.addWidget(caption)
        self.setWidget(body)
        self.body = body

    def content_width(self) -> int:
        return self.body.minimumSizeHint().width()

    def add(self, widget: QWidget, stretch: int = 0) -> None:
        self.column.addWidget(widget, stretch)

    def finish(self) -> None:
        self.column.addStretch(1)

    def refresh(self) -> None:
        return None
