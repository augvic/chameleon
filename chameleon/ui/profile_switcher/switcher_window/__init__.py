from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QPixmap, QScreen
from PySide6.QtWidgets import QWidget

CARD_SIZE = QSize(232, 206)
CARD_PADDING = 14
MODIFIER_KEYS = frozenset({Qt.Key.Key_Meta, Qt.Key.Key_Super_L, Qt.Key.Key_Super_R, Qt.Key.Key_Alt, Qt.Key.Key_Control, Qt.Key.Key_Shift})
SHORTCUT_MODIFIERS = Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ControlModifier
# Fully black: the theme switch inside apps and the desktop's own wallpaper cross-fade both happen unseen.
VEIL_DARKNESS = 1.0
THUMBNAIL_SIZE = QSize(208, 117)
CARD_GAP = 18
VISIBLE_CARDS = 7


@dataclass(frozen=True)
class SwitcherCard:
    name: str
    details: tuple[str, ...]
    accent: str
    thumbnail: QPixmap


class SwitcherWindow(QWidget):
    """One screen-sized, see-through layer per monitor. The primary one shows the profile cards; where the screen
    cannot be faded as a whole, every one of them darkens into the veil the theme change happens behind."""

    next_requested = Signal()
    previous_requested = Signal()
    commit_requested = Signal()
    cancel_requested = Signal()
    card_clicked = Signal(int)
    card_hovered = Signal(int)
    first_painted = Signal()
    keys_released = Signal()

    def __init__(self, screen: QScreen, shows_cards: bool) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Chameleon profile switcher")
        self.setScreen(screen)
        # The fixed size keeps tiling window managers from arranging the layer like an ordinary window.
        self.setFixedSize(screen.geometry().size())
        self.move(screen.geometry().topLeft())
        self.shows_cards = shows_cards
        self.cards: list[SwitcherCard] = []
        self.selected = 0
        # The card the visible strip is centred on. It follows the keyboard; a choice made with the pointer leaves the
        # strip where it is, so the card does not slide away from under the cursor.
        self.centre = 0
        self.hovered: int | None = None
        self.last_pointer: QPointF | None = None
        self.message = ""
        self.backdrop = 0.0
        self.cards_opacity = 0.0
        self.veil = 0.0
        self.card_rects: list[tuple[int, QRectF]] = []
        self.painted = False
        self.setMouseTracking(True)

    def set_cards(self, cards: list[SwitcherCard], selected: int, recentre: bool = True) -> None:
        self.cards = cards
        self.selected = selected
        if recentre:
            self.centre = selected
        self.update()

    def set_levels(self, backdrop: float, cards: float, veil: float) -> None:
        self.backdrop, self.cards_opacity, self.veil = backdrop, cards, veil
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.painted:
            self.painted = True
            self.first_painted.emit()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(0, 0, 0, int(255 * self.backdrop)))
        if self.shows_cards and self.cards_opacity > 0:
            painter.setOpacity(self.cards_opacity)
            self.paint_cards(painter)
            painter.setOpacity(1.0)
        if self.veil > 0:
            painter.fillRect(self.rect(), QColor(0, 0, 0, int(255 * VEIL_DARKNESS * self.veil)))
        painter.end()

    def visible_indices(self) -> list[int]:
        count = len(self.cards)
        if count <= VISIBLE_CARDS:
            return list(range(count))
        half = VISIBLE_CARDS // 2
        return [(self.centre + offset) % count for offset in range(-half, half + 1)]

    def card_width(self) -> int:
        """Every card is as wide as the longest name or detail line, so no text is ever cut."""
        name_metrics = QFontMetrics(self.name_font())
        detail_metrics = QFontMetrics(self.detail_font())
        widths = [name_metrics.horizontalAdvance(card.name) for card in self.cards]
        widths += [detail_metrics.horizontalAdvance(line) for card in self.cards for line in card.details]
        return max(CARD_SIZE.width(), max(widths, default=0) + 2 * CARD_PADDING)

    def name_font(self) -> QFont:
        font = QFont(self.font())
        font.setPointSizeF(11.5)
        font.setBold(True)
        return font

    def detail_font(self) -> QFont:
        font = QFont(self.font())
        font.setPointSizeF(9)
        return font

    def paint_cards(self, painter: QPainter) -> None:
        indices = self.visible_indices()
        card_width = self.card_width()
        width = len(indices) * card_width + (len(indices) - 1) * CARD_GAP
        left = (self.width() - width) / 2
        top = (self.height() - CARD_SIZE.height()) / 2
        self.card_rects = []
        if self.message:
            self.paint_message(painter)
        for position, index in enumerate(indices):
            rect = QRectF(left + position * (card_width + CARD_GAP), top, card_width, CARD_SIZE.height())
            self.card_rects.append((index, rect))
            self.paint_card(painter, self.cards[index], rect, index == self.selected)

    def paint_card(self, painter: QPainter, card: SwitcherCard, rect: QRectF, selected: bool) -> None:
        accent = QColor(card.accent)
        outline = QPainterPath()
        outline.addRoundedRect(rect, 18, 18)
        painter.fillPath(outline, QColor(30, 30, 34, 235))
        painter.setPen(QPen(accent if selected else QColor(255, 255, 255, 40), 3 if selected else 1))
        painter.drawPath(outline)
        thumbnail_rect = QRectF(rect.center().x() - THUMBNAIL_SIZE.width() / 2, rect.top() + 12, THUMBNAIL_SIZE.width(), THUMBNAIL_SIZE.height())
        clip = QPainterPath()
        clip.addRoundedRect(thumbnail_rect, 10, 10)
        painter.save()
        painter.setClipPath(clip)
        painter.drawPixmap(thumbnail_rect.toRect(), card.thumbnail)
        painter.restore()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        painter.drawEllipse(QRectF(thumbnail_rect.right() - 30, thumbnail_rect.bottom() - 30, 22, 22))
        painter.setPen(QPen(QColor(255, 255, 255, 230), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(thumbnail_rect.right() - 30, thumbnail_rect.bottom() - 30, 22, 22))
        painter.setFont(self.name_font())
        painter.setPen(QColor("#ffffff"))
        name_rect = QRectF(rect.left() + CARD_PADDING, thumbnail_rect.bottom() + 10, rect.width() - 2 * CARD_PADDING, 22)
        painter.drawText(name_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, card.name)
        painter.setFont(self.detail_font())
        painter.setPen(QColor(255, 255, 255, 160))
        line_top = name_rect.bottom() + 2
        for line in card.details:
            painter.drawText(QRectF(rect.left() + CARD_PADDING, line_top, rect.width() - 2 * CARD_PADDING, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, line)
            line_top += 18

    def paint_message(self, painter: QPainter) -> None:
        font = QFont(self.font())
        font.setPointSizeF(13)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        area = QRectF(0, self.height() / 2 + CARD_SIZE.height() / 2 + 24, self.width(), 40)
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.message)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Tab, Qt.Key.Key_Down):
            self.next_requested.emit()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Backtab, Qt.Key.Key_Up):
            self.previous_requested.emit()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.commit_requested.emit()
        elif key == Qt.Key.Key_Escape:
            self.cancel_requested.emit()

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() in MODIFIER_KEYS and not (event.modifiers() & SHORTCUT_MODIFIERS):
            self.keys_released.emit()

    def card_at(self, position: QPointF) -> int | None:
        for index, rect in self.card_rects:
            if rect.contains(position):
                return index
        return None

    def set_hovered(self, index: int | None) -> None:
        if index == self.hovered:
            return
        self.hovered = index
        if index is None:
            self.unsetCursor()
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        # The layer opens under a cursor that may already rest on a card; only a real movement picks with the pointer,
        # so the profile the shortcut preselected is not replaced the moment the switcher appears.
        position = event.position()
        if self.last_pointer is None or self.last_pointer == position:
            self.last_pointer = position
            return
        self.last_pointer = position
        index = self.card_at(position)
        self.set_hovered(index)
        if index is not None:
            self.card_hovered.emit(index)

    def leaveEvent(self, event: QEvent) -> None:
        self.set_hovered(None)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        index = self.card_at(event.position())
        if index is None:
            self.cancel_requested.emit()
        else:
            self.card_clicked.emit(index)
