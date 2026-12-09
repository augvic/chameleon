import copy
import logging
from concurrent.futures import Future
from pathlib import Path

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

from ...models import Appearance, ApplyReport, BackendResult, ProfileEntry
from ..context import UiContext
from ..widgets import PageScaffold
from ..profile_switch_events import ProfileSwitchEvents
from ..reopen_prompt import ReopenPrompt
from ..screen_fade import ScreenFade
from .apply_report_dialog import ApplyReportDialog
from .apply_transition import ApplyTransition
from .pages import AccentColorPage, BackupsPage, ColorSchemesPage, CursorsPage, FontsPage, IconsPage, PortalsPage, ProfilesPage, WallpaperPage, WindowBordersPage
from .preview_window import PreviewWindow


SIDEBAR_MARGIN = 10
MINIMUM_WIDTH = 860
MINIMUM_HEIGHT = 600
# The desktop shell and open apps redraw in their new colors shortly after the settings change.
DESKTOP_SETTLE_SECONDS = 0.5
# GNOME Shell cross-fades a new wallpaper for about a second; it finishes behind the dark screen.
WALLPAPER_SETTLE_SECONDS = 1.1
# Applied apart, before the screen darkens, when it needs the administrator password.
LOGIN_SCREEN = frozenset({"login_screen"})

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, context: UiContext) -> None:
        super().__init__()
        self.context = context
        # Always see-through: the window paints its own background, solid or at a translucent scheme's opacity
        # (ApplicationTheme), and the attribute only takes effect when set before the window first shows.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.preview_window: PreviewWindow | None = None
        self.transition: ApplyTransition[ApplyReport] = ApplyTransition(ScreenFade(context.configuration, context.command_runner))
        self.applied_wallpaper = context.draft.appearance.wallpaper.desktop
        self.reopen_prompt = ReopenPrompt(context.actions.reopen_apps, context.preferences, context.synchronization)
        self.applied_look = self.reopen_prompt.look(context.draft.appearance)
        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self.transition.restore_screen)
        self.setWindowTitle(context.configuration.application_name)
        self.resize(1080, 800)
        self.build_pages()
        self.build_layout()
        context.draft.replaced.connect(self.refresh_pages)
        # What the system wears now, to tell whether the draft holds changes of the user's own.
        self.applied_appearance = copy.deepcopy(context.draft.appearance)
        self.switch_events = ProfileSwitchEvents(context.configuration)
        self.switch_events.applied.connect(self.follow_switch)
        self.switch_events.watch()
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
        # The window's background, painted here: a see-through window paints none of its own (ApplicationTheme).
        central.setObjectName("chameleonSurface")
        central.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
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
        self.apply_button = QPushButton("Apply")
        self.apply_button.setObjectName("applyButton")
        self.apply_button.setDefault(True)
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button)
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
        """Applies behind a dark screen, like switching profiles, so panels and apps change their look unseen. A login
        screen that needs the administrator password is updated first, while the password dialog can be seen."""
        if self.transition.busy:
            return
        draft = copy.deepcopy(self.context.draft.appearance)
        # Asked first, so closing the question cancels before anything (the login screen included) has changed.
        relaunches = self.reopen_prompt.choose(self) if self.reopen_prompt.look(draft) != self.applied_look else []
        if relaunches is None:
            # The question about reopening apps was closed: nothing is applied.
            return
        skipping: frozenset[str] = frozenset()
        login_result: BackendResult | None = None
        if self.context.actions.update_login_screen.needs_password(draft):
            login_result = self.context.error_reporter.run(self, lambda: self.context.actions.update_login_screen.execute(draft), busy=True)
            skipping = LOGIN_SCREEN
        settle = max(DESKTOP_SETTLE_SECONDS, WALLPAPER_SETTLE_SECONDS if draft.wallpaper.desktop != self.applied_wallpaper else 0.0)
        self.apply_button.setEnabled(False)
        self.status.setText("Applying…")
        actions = self.context.actions
        self.transition.run(
            lambda: actions.reopen_apps.around(relaunches, lambda: actions.apply_appearance.execute(draft, skipping)),
            settle,
            lambda: self.restyle(draft),
            lambda future: self.applied(future, draft, login_result),
        )

    def follow_switch(self, profile_path: str) -> None:
        """The quick switcher applied a profile: Chameleon wears it too, as after its own Apply. The pages show it
        unless the user is in the middle of changes of their own, which are kept."""
        path = Path(profile_path)
        try:
            appearance = self.context.actions.load_profile.execute(ProfileEntry(path.stem, path))
        except Exception:
            logger.exception("Could not read the profile the switcher applied")
            return
        self.restyle(appearance)
        unchanged = self.context.draft.appearance == self.applied_appearance
        self.applied_wallpaper = appearance.wallpaper.desktop
        self.applied_look = self.reopen_prompt.look(appearance)
        self.applied_appearance = copy.deepcopy(appearance)
        if unchanged:
            self.context.draft.replace(appearance)
            self.status.setText(f"Switched to {appearance.name or path.stem}")

    def restyle(self, draft: Appearance) -> None:
        """Chameleon takes the new look too, while the screen is still dark."""
        application = QApplication.instance()
        if isinstance(application, QApplication):
            self.context.application_theme.apply(application, draft)
            self.fit_sidebar()
            self.fit_minimum_size()

    def applied(self, future: Future[ApplyReport], draft: Appearance, login_result: BackendResult | None) -> None:
        self.apply_button.setEnabled(True)
        report = self.context.error_reporter.run(self, future.result)
        if report is None:
            self.status.setText("Not applied")
            return
        self.applied_wallpaper = draft.wallpaper.desktop
        self.applied_look = self.reopen_prompt.look(draft)
        self.applied_appearance = copy.deepcopy(draft)
        if login_result is not None:
            report.results.append(login_result)
        self.backups_page.refresh()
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
