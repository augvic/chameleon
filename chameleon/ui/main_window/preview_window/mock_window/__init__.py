from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .....models import Appearance, FontSpec
from ....context import UiContext
from ....icon_samples import RECOLORABLE_PREFIXES, SAMPLE_ICONS
from ....scheme_palette import SchemeColors
from ....widgets import IconGrid


class MockWindow(QFrame):
    """A small application window drawn with a toolkit's colors, the accent color, the fonts and the icons.

    Every color comes from one style sheet built from SchemeColors, so a change reaches every widget at once."""

    def __init__(self, context: UiContext, title: str) -> None:
        super().__init__()
        self.context = context
        self.setObjectName("mockWindow")
        self.setMinimumWidth(380)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 14)
        column.setSpacing(10)
        self.header = QLabel(title)
        self.header.setObjectName("mockHeader")
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.header.setMinimumHeight(42)
        column.addWidget(self.header)
        body = QWidget()
        body.setObjectName("mockBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(14, 0, 14, 0)
        self.icons = IconGrid(columns=6)
        body_layout.addWidget(self.icons)
        self.entry = QLineEdit("Selected text in a field")
        self.entry.selectAll()
        body_layout.addWidget(self.entry)
        self.rows = QListWidget()
        self.rows.addItems(["Documents", "Pictures", "Projects", "Music"])
        self.rows.setCurrentRow(1)
        self.rows.setMaximumHeight(110)
        body_layout.addWidget(self.rows)
        body_layout.addLayout(self.build_buttons())
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setValue(65)
        self.progress = QProgressBar()
        self.progress.setValue(40)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(10)
        body_layout.addWidget(self.slider)
        body_layout.addWidget(self.progress)
        self.interface_text = QLabel("The quick brown fox jumps over the lazy dog.")
        self.document_text = QLabel("Documents use their own font, often a little larger for long reading.")
        self.document_text.setWordWrap(True)
        self.monospace_text = QLabel("$ chameleon --apply ~/look.json")
        for label in (self.interface_text, self.document_text, self.monospace_text):
            body_layout.addWidget(label)
        column.addWidget(body)

    def build_buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.check = QCheckBox("Show hidden files")
        self.check.setChecked(True)
        row.addWidget(self.check)
        row.addStretch(1)
        self.cancel = QPushButton("Cancel")
        self.cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.suggested = QPushButton("Open")
        self.suggested.setObjectName("suggested")
        self.suggested.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row.addWidget(self.cancel)
        row.addWidget(self.suggested)
        return row

    def show_appearance(self, colors: SchemeColors, appearance: Appearance, icon_theme: str) -> None:
        self.setStyleSheet(self.style_sheet(colors))
        self.apply_fonts(appearance)
        self.render_icons(icon_theme, colors.accent)

    def style_sheet(self, c: SchemeColors) -> str:
        return f"""
QFrame#mockWindow {{ background: {c.window}; border: 1px solid {c.border}; border-radius: 12px; }}
QWidget#mockBody {{ background: transparent; }}
QLabel#mockHeader {{ background: {c.header}; color: {c.header_text}; border-top-left-radius: 12px; border-top-right-radius: 12px; }}
QLabel {{ color: {c.window_text}; background: transparent; }}
QCheckBox {{ color: {c.window_text}; spacing: 8px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 3px; border: 1px solid {c.border}; background: {c.base}; }}
QCheckBox::indicator:checked {{ background: {c.accent}; border-color: {c.accent}; }}
QLineEdit {{ background: {c.base}; color: {c.text}; border: 2px solid {c.accent}; border-radius: 6px; padding: 3px 6px;
    selection-background-color: {c.accent}; selection-color: {c.accent_text}; }}
QListWidget {{ background: {c.base}; color: {c.text}; border: 1px solid {c.border}; border-radius: 6px; outline: none; }}
QListWidget::item {{ padding: 1px 4px; }}
QListWidget::item:selected {{ background: {c.accent}; color: {c.accent_text}; }}
QPushButton {{ background: {c.button}; color: {c.button_text}; border: 1px solid {c.border}; border-radius: 6px; padding: 5px 16px; }}
QPushButton#suggested {{ background: {c.accent}; color: {c.accent_text}; border-color: {c.accent}; }}
QSlider::groove:horizontal {{ height: 4px; background: {c.border}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c.button}; border: 1px solid {c.border}; width: 16px; margin: -7px 0; border-radius: 8px; }}
QProgressBar {{ background: {c.base}; border: 1px solid {c.border}; border-radius: 5px; }}
QProgressBar::chunk {{ background: {c.accent}; border-radius: 4px; }}
"""

    def apply_fonts(self, appearance: Appearance) -> None:
        fonts = appearance.fonts
        self.setFont(self.qfont(fonts.interface, fonts.scaling))
        header_font = self.qfont(fonts.window_title, fonts.scaling)
        header_font.setBold(True)
        self.header.setFont(header_font)
        self.document_text.setFont(self.qfont(fonts.document, fonts.scaling))
        self.monospace_text.setFont(self.qfont(fonts.monospace, fonts.scaling))

    def qfont(self, font: FontSpec, scaling: float) -> QFont:
        qfont = QFont(font.family)
        qfont.setPointSizeF(max(1.0, font.size * scaling))
        return qfont

    def render_icons(self, icon_theme: str, accent: str) -> None:
        factory = self.context.pixmap_factory
        pixmaps: list[tuple[str, QPixmap]] = []
        for label, names in SAMPLE_ICONS[:12]:
            path = self.context.catalog.icon_lookup.find(icon_theme, names, 48) if icon_theme else None
            if path is not None and path.suffix == ".svg" and path.name.startswith(RECOLORABLE_PREFIXES):
                pixmaps.append((label, factory.recolored_svg(path, accent, 40)))
            else:
                pixmaps.append((label, factory.icon_file(path, 40)))
        self.icons.set_pixmaps(pixmaps)
