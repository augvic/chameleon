from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ...context import UiContext
from ...widgets import CursorStrip, MockWindow

class PreviewWindow(QDialog):
    """Shows what GTK and Qt apps will look like with the draft, before anything is applied."""

    def __init__(self, context: UiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.context = context
        self.setWindowTitle("Live Preview")
        self.resize(900, 720)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        columns = QHBoxLayout()
        columns.setSpacing(20)
        self.gtk_caption, self.gtk = self.add_column(columns, "GTK")
        self.qt_caption, self.qt = self.add_column(columns, "Qt")
        layout.addLayout(columns)
        self.cursors = CursorStrip(context.pixmap_factory, 48)
        layout.addWidget(self.cursors)
        layout.addLayout(self.build_footer())
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.refresh_preview)
        context.draft.changed.connect(self.timer.start)
        self.refresh_preview()

    def add_column(self, columns: QHBoxLayout, title: str) -> tuple[QLabel, MockWindow]:
        column = QVBoxLayout()
        caption = QLabel(title)
        caption.setObjectName("sectionTitle")
        mock = MockWindow(self.context, "Files")
        column.addWidget(caption)
        column.addWidget(mock)
        column.addStretch(1)
        columns.addLayout(column)
        return caption, mock

    def build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        note = QLabel("A close approximation. Apply to see real applications.")
        note.setObjectName("sectionCaption")
        footer.addWidget(note, 1)
        launcher = self.context.actions.launch_gtk_preview
        self.gtk_version = 4 if launcher.is_supported(4) else 3
        if launcher.is_supported(self.gtk_version):
            real = QPushButton("Open a real GTK window")
            real.clicked.connect(self.open_real_gtk)
            footer.addWidget(real)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        footer.addWidget(close)
        return footer

    def refresh_preview(self) -> None:
        appearance = self.context.synchronization.resolve(self.context.draft.appearance)
        toolkits = self.context.synchronization.toolkits(appearance)
        gtk_name = toolkits.gtk_custom.name if toolkits.gtk_custom else f"Adwaita {'Dark' if toolkits.gtk_dark else 'Light'}"
        self.gtk_caption.setText(f"GTK — {gtk_name}")
        custom_qt = self.context.catalog.custom_schemes.find_by_kde_name(toolkits.kde_color_scheme)
        self.qt_caption.setText(f"Qt — {custom_qt.name if custom_qt else toolkits.kde_color_scheme}")
        palette = self.context.scheme_palette
        self.gtk.show_appearance(palette.gtk(appearance, toolkits.gtk_dark, toolkits.gtk_custom), appearance, toolkits.gtk_icon_theme)
        self.qt.show_appearance(palette.qt(appearance, toolkits.kde_color_scheme, toolkits.qt_dark), appearance, toolkits.qt_icon_theme)
        theme = appearance.cursors.theme
        self.cursors.set_images(self.context.catalog.cursor_themes.preview_images(theme, appearance.cursors.size) if theme else [])

    def open_real_gtk(self) -> None:
        toolkits = self.context.synchronization.toolkits(self.context.draft.appearance)
        launcher = self.context.actions.launch_gtk_preview
        self.context.error_reporter.run(self, lambda: launcher.execute(toolkits.gtk_theme, self.gtk_version, toolkits.gtk_dark))
