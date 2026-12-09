import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from ..actions import Actions
from ..backends import Backends
from ..catalog import Catalog
from ..configuration import Configuration
from ..environment import CommandRunner
from ..preferences import Preferences
from ..models import Appearance, Desktop, DisplayManager
from ..palette import ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer
from ..synchronization import Synchronization
from .application_theme import ApplicationTheme
from .context import UiContext
from .draft import AppearanceDraft
from .error_reporter import ErrorReporter
from .add_on_prompt import AddOnPrompt
from .main_window import MainWindow
from .pixmap_factory import PixmapFactory
from .profile_switcher import ProfileSwitcher
from .scheme_palette import SchemePalette
from .thumbnailer import Thumbnailer
from .style_sheet import STYLE_SHEET

ICON_PATH = Path(__file__).with_name("icon.png")
INTEGRATION_DELAY_MILLISECONDS = 3000
# The add-on question waits for the main window to be shown and settled.
ADD_ON_DELAY_MILLISECONDS = 1200
logger = logging.getLogger(__name__)


class Ui:
    def __init__(
        self,
        configuration: Configuration,
        desktop: Desktop,
        display_manager: DisplayManager,
        catalog: Catalog,
        backends: Backends,
        actions: Actions,
        synchronization: Synchronization,
        color_math: ColorMath,
        palette_builder: QtPaletteBuilder,
        svg_recolorer: SvgRecolorer,
        custom_scheme_builder: CustomSchemeBuilder,
        command_runner: CommandRunner,
        preferences: Preferences,
    ) -> None:
        self.configuration = configuration
        self.desktop = desktop
        self.display_manager = display_manager
        self.catalog = catalog
        self.backends = backends
        self.actions = actions
        self.synchronization = synchronization
        self.color_math = color_math
        self.palette_builder = palette_builder
        self.svg_recolorer = svg_recolorer
        self.custom_scheme_builder = custom_scheme_builder
        self.command_runner = command_runner
        self.preferences = preferences

    @staticmethod
    def refuse(arguments: list[str], message: str) -> int:
        """Outside GNOME Chameleon only says why it does nothing."""
        application = QApplication(arguments)
        application.setApplicationName("Chameleon")
        QMessageBox.warning(None, "Chameleon", message)
        return 1

    def run(self, arguments: list[str]) -> int:
        application = self.create_application(arguments)
        context = self.build_context()
        context.application_theme.apply(application, context.draft.appearance)
        self.integrate_desktop()
        window = MainWindow(context)
        window.show()
        add_on_prompt = AddOnPrompt(self.catalog.add_ons, self.actions.install_add_ons, self.preferences)
        # Once the window is in place, so the question has something to sit on.
        QTimer.singleShot(ADD_ON_DELAY_MILLISECONDS, lambda: add_on_prompt.offer(window))
        return application.exec()

    def integrate_desktop(self) -> None:
        """Quietly keeps the menu entry and the switcher shortcut pointing at this copy of Chameleon; problems only go
        to the log."""
        try:
            changed = self.actions.integrate_desktop.execute()
        except Exception:
            logger.exception("Could not integrate Chameleon with the desktop")
            return
        if changed:
            logger.info("Desktop integration updated: %s", "; ".join(changed))

    def run_switcher(self, arguments: list[str], show_now: bool) -> int:
        """Runs the resident switcher. Started by D-Bus on the first press of the shortcut (show_now) or ahead of
        time (not show_now); when one is already running, it is just asked to show."""
        application = self.create_application(arguments)
        switcher = ProfileSwitcher(
            self.configuration,
            self.desktop,
            self.command_runner,
            self.actions,
            self.preferences,
            self.synchronization,
            Thumbnailer(self.configuration, self.command_runner),
        )
        if not switcher.register():
            if show_now:
                switcher.ask_running_switcher()
            return 0
        application.setQuitOnLastWindowClosed(False)
        switcher.warm_up(application)
        if show_now:
            switcher.next_pressed(os.environ.get("XDG_ACTIVATION_TOKEN", ""))
        # After the first frame: the switcher is what the user is waiting for.
        QTimer.singleShot(INTEGRATION_DELAY_MILLISECONDS, self.integrate_desktop)
        return application.exec()

    def create_application(self, arguments: list[str]) -> QApplication:
        application = QApplication(arguments)
        application.setApplicationName(self.configuration.application_name)
        application.setApplicationVersion(self.configuration.version)
        application.setDesktopFileName(self.configuration.application_id)
        application.setWindowIcon(QIcon(str(ICON_PATH)))
        application.setStyleSheet(STYLE_SHEET)
        return application

    def build_context(self) -> UiContext:
        scheme_palette = SchemePalette(self.catalog.kde_color_schemes, self.color_math, self.custom_scheme_builder)
        return UiContext(
            configuration=self.configuration,
            desktop=self.desktop,
            display_manager=self.display_manager,
            draft=AppearanceDraft(self.initial_appearance()),
            catalog=self.catalog,
            backends=self.backends,
            actions=self.actions,
            synchronization=self.synchronization,
            color_math=self.color_math,
            palette_builder=self.palette_builder,
            svg_recolorer=self.svg_recolorer,
            pixmap_factory=PixmapFactory(self.svg_recolorer),
            error_reporter=ErrorReporter(str(self.configuration.log_file)),
            scheme_palette=scheme_palette,
            application_theme=ApplicationTheme(self.synchronization, scheme_palette, self.color_math),
            thumbnailer=Thumbnailer(self.configuration, self.command_runner),
            preferences=self.preferences,
            command_runner=self.command_runner,
        )

    def initial_appearance(self) -> Appearance:
        try:
            return self.actions.capture_appearance.execute()
        except Exception:
            logger.exception("Could not read the current appearance; starting from defaults")
            print("Chameleon: could not read the current appearance, starting from defaults.", file=sys.stderr)
            return Appearance()
