import logging
import sys

from .actions import Actions
from .backends import Backends
from .catalog import Catalog
from .cli import SWITCH_PROFILE, SWITCHER_DAEMON, Cli
from .configuration import Configuration
from .environment import Environment
from .formatting import FontFormatter
from .preferences import Preferences
from .palette import ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer
from .serialization import AppearanceCodec, CustomSchemeCodec
from .synchronization import Synchronization


class Chameleon:
    """Composition root: every component is built here, in dependency order, and nowhere else."""

    def __init__(self) -> None:
        self.build_configuration()
        self.build_infrastructure()
        self.build_domain()
        self.build_actions()

    def build_configuration(self) -> None:
        self.configuration = Configuration()
        self.configuration.ensure_directories()
        logging.basicConfig(
            filename=self.configuration.log_file,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )

    def build_infrastructure(self) -> None:
        self.environment = Environment(self.configuration)
        self.preferences = Preferences(self.configuration)
        self.color_math = ColorMath()
        self.custom_scheme_codec = CustomSchemeCodec(self.color_math)
        self.custom_scheme_builder = CustomSchemeBuilder(self.color_math)
        self.catalog = Catalog(self.configuration, self.environment, self.custom_scheme_codec, self.color_math, self.custom_scheme_builder)

    def build_domain(self) -> None:
        self.font_formatter = FontFormatter()
        self.palette_builder = QtPaletteBuilder(self.color_math)
        self.svg_recolorer = SvgRecolorer(self.color_math)
        self.codec = AppearanceCodec(self.color_math)
        self.synchronization = Synchronization(
            self.environment.desktop,
            self.catalog.qt_styles,
            self.catalog.qt_platform_themes,
            self.catalog.kvantum_themes,
            self.catalog.color_schemes,
            self.custom_scheme_builder,
            self.catalog.icon_families,
            self.catalog.gtk_themes,
        )
        self.backends = Backends(
            self.configuration,
            self.environment,
            self.catalog,
            self.font_formatter,
            self.color_math,
            self.palette_builder,
            self.custom_scheme_builder,
            self.preferences,
        )

    def build_actions(self) -> None:
        self.actions = Actions(
            self.configuration,
            self.environment,
            self.catalog,
            self.backends,
            self.synchronization,
            self.codec,
            self.font_formatter,
            self.color_math,
            self.svg_recolorer,
            self.custom_scheme_codec,
            self.custom_scheme_builder,
            self.preferences,
        )

    def run(self, arguments: list[str]) -> int:
        cli = Cli(self.actions, self.codec)
        if cli.wants_cli(arguments):
            targets = [(backend.key, backend.label, backend.is_available()) for backend in self.backends.all]
            return cli.run(arguments, targets)
        from .ui import Ui

        ui = Ui(
            self.configuration,
            self.environment.desktop,
            self.environment.display_manager,
            self.catalog,
            self.backends,
            self.actions,
            self.synchronization,
            self.color_math,
            self.palette_builder,
            self.svg_recolorer,
            self.custom_scheme_builder,
            self.environment.command_runner,
            self.preferences,
        )
        if SWITCH_PROFILE in arguments or SWITCHER_DAEMON in arguments:
            return ui.run_switcher([sys.argv[0]], show_now=SWITCH_PROFILE in arguments)
        return ui.run([sys.argv[0], *arguments])
