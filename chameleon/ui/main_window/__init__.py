from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...models import ApplyReport
from ..context import UiContext
from ..widgets import PageScaffold
from .apply_report_dialog import ApplyReportDialog
from .pages import AccentColorPage, BackupsPage, ColorSchemesPage, CursorsPage, FontsPage, IconsPage, PortalsPage, ProfilesPage, WallpaperPage, WindowBordersPage
from .preview_window import PreviewWindow


SIDEBAR_MARGIN = 10
MINIMUM_WIDTH = 860
MINIMUM_HEIGHT = 600


class MainWindow(QMainWindow):
    def __init__(self, context: UiContext) -> None:
        super().__init__()
        self.context = context
        self.preview_window: PreviewWindow | None = None
        self.setWindowTitle(context.configuration.application_name)
        self.resize(1080, 800)
        self.build_pages()
        self.build_layout()
        context.draft.replaced.connect(self.refresh_pages)
        context.draft.changed.connect(lambda: self.status.setText("Changes not applied yet"))

    def build_pages(self) -> None:
        context = self.context
        self.backups_page = BackupsPage(context)
        self.pages: list[tuple[str, str, PageScaffold]] = [
            ("Color Schemes", "preferences-desktop-theme", ColorSchemesPage(context)),
            ("Accent Color", "preferences-desktop-color", AccentColorPage(context)),
            ("Wallpaper", "preferences-desktop-wallpaper", WallpaperPage(context)),
            ("Window Borders", "preferences-system-windows", WindowBordersPage(context)),
            ("Icons", "preferences-desktop-icons", IconsPage(context)),
            ("Cursors", "preferences-desktop-cursors", CursorsPage(context)),
            ("Fonts", "preferences-desktop-font", FontsPage(context)),
            ("Dialogs", "document-open", PortalsPage(context)),
            ("Profiles", "document-save", ProfilesPage(context)),
            ("Backups", "document-revert", self.backups_page),
        ]

    def build_layout(self) -> None:
        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setIconSize(QSize(20, 20))
        self.navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.navigation.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stack = QStackedWidget()
        for label, icon_name, page in self.pages:
            self.navigation.addItem(QListWidgetItem(QIcon.fromTheme(icon_name), label))
            self.stack.addWidget(page)
        self.navigation.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(SIDEBAR_MARGIN, SIDEBAR_MARGIN, SIDEBAR_MARGIN, SIDEBAR_MARGIN)
        sidebar_layout.addWidget(self.navigation)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.sidebar)
        body.addWidget(self.stack, 1)
        central = QWidget()
        column = QVBoxLayout(central)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addLayout(body, 1)
        column.addWidget(self.build_action_bar())
        self.setCentralWidget(central)
        self.fit_sidebar()
        self.fit_minimum_size()

    def fit_minimum_size(self) -> None:
        """Small enough to be flexible, never so small that a page needs sideways scrolling or squeezes its text."""
        widest_page = max(page.content_width() for _label, _icon, page in self.pages)
        scroll_bar = self.pages[0][2].verticalScrollBar().sizeHint().width()
        sidebar = self.navigation.width() + 2 * SIDEBAR_MARGIN + 1
        self.setMinimumSize(max(sidebar + widest_page + scroll_bar + 8, MINIMUM_WIDTH), MINIMUM_HEIGHT)

    def fit_sidebar(self) -> None:
        """The sidebar is exactly as wide as its longest tab name, so nobody has to resize it."""
        self.navigation.ensurePolished()
        metrics = self.navigation.fontMetrics()
        widest = max(metrics.horizontalAdvance(label) for label, _icon, _page in self.pages)
        item_padding = 2 * 12 + self.navigation.iconSize().width() + 10
        self.navigation.setFixedWidth(widest + item_padding + 8)

    def build_action_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("actionBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        self.status = QLabel(f"Desktop: {', '.join(self.context.desktop.identifiers) or 'unknown'} · {self.context.desktop.session_type}")
        self.status.setObjectName("sectionCaption")
        layout.addWidget(self.status, 1)
        preview = QPushButton("Live Preview")
        preview.setToolTip("See GTK and Qt apps with these settings before applying")
        preview.clicked.connect(self.open_preview)
        layout.addWidget(preview)
        capture = QPushButton("Read current system")
        capture.setToolTip("Discard the draft and load what the system uses right now")
        capture.clicked.connect(self.capture)
        layout.addWidget(capture)
        apply = QPushButton("Apply")
        apply.setObjectName("applyButton")
        apply.setDefault(True)
        apply.clicked.connect(self.apply)
        layout.addWidget(apply)
        return bar

    def open_preview(self) -> None:
        if self.preview_window is None:
            self.preview_window = PreviewWindow(self.context, self)
        self.preview_window.show()
        self.preview_window.raise_()
        self.preview_window.activateWindow()

    def refresh_pages(self) -> None:
        for _label, _icon, page in self.pages:
            page.refresh()

    def capture(self) -> None:
        appearance = self.context.error_reporter.run(self, self.context.actions.capture_appearance.execute, busy=True)
        if appearance is not None:
            self.context.draft.replace(appearance)
            self.status.setText("Loaded the current system appearance")

    def apply(self) -> None:
        draft = self.context.draft.appearance
        report = self.context.error_reporter.run(self, lambda: self.context.actions.apply_appearance.execute(draft), busy=True)
        if report is None:
            return
        self.backups_page.refresh()
        application = QApplication.instance()
        if isinstance(application, QApplication):
            self.context.application_theme.apply(application, draft)
            self.fit_sidebar()
            self.fit_minimum_size()
        self.show_report(report)

    def restart_notice(self) -> str:
        notice = "Close and reopen applications to see the changes."
        platform_theme = self.context.synchronization.toolkits(self.context.draft.appearance).qt_platform_theme
        if platform_theme != self.context.configuration.session_qt_platform_theme:
            notice += f"\n\nLog out and back in once so Qt applications start with the “{platform_theme or 'default'}” platform theme; until then they can show wrong colors."
        return notice

    def show_report(self, report: ApplyReport) -> None:
        failures = report.failures
        self.status.setText("Applied" if not failures else f"Applied with {len(failures)} problem(s)")
        ApplyReportDialog(report, self.restart_notice(), self).exec()
