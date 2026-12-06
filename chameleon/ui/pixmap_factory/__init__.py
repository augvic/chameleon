from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ...models import CursorImage
from ...palette import SvgRecolorer


class PixmapFactory:
    def __init__(self, svg_recolorer: SvgRecolorer) -> None:
        self.svg_recolorer = svg_recolorer

    def cursor(self, image: CursorImage) -> QPixmap:
        qimage = QImage(image.argb_pixels, image.width, image.height, image.width * 4, QImage.Format.Format_ARGB32_Premultiplied)
        return QPixmap.fromImage(qimage.copy())

    def icon_file(self, path: Path | None, size: int) -> QPixmap:
        if path is None:
            return self.empty(size)
        return QIcon(str(path)).pixmap(QSize(size, size))

    def recolored_svg(self, path: Path, color: str, size: int) -> QPixmap:
        try:
            svg = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return self.icon_file(path, size)
        renderer = QSvgRenderer(QByteArray(self.svg_recolorer.recolor(svg, color).encode("utf-8")))
        pixmap = self.empty(size)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return pixmap

    def empty(self, size: int) -> QPixmap:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        return pixmap
