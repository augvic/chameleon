from dataclasses import dataclass

from ...actions import Actions
from ...backends import Backends
from ...catalog import Catalog
from ...configuration import Configuration
from ...models import Desktop
from ...palette import ColorMath, QtPaletteBuilder, SvgRecolorer
from ...synchronization import Synchronization
from ..application_theme import ApplicationTheme
from ..draft import AppearanceDraft
from ..error_reporter import ErrorReporter
from ..pixmap_factory import PixmapFactory
from ..scheme_palette import SchemePalette


@dataclass
class UiContext:
    configuration: Configuration
    desktop: Desktop
    draft: AppearanceDraft
    catalog: Catalog
    backends: Backends
    actions: Actions
    synchronization: Synchronization
    color_math: ColorMath
    palette_builder: QtPaletteBuilder
    svg_recolorer: SvgRecolorer
    pixmap_factory: PixmapFactory
    error_reporter: ErrorReporter
    scheme_palette: SchemePalette
    application_theme: ApplicationTheme
