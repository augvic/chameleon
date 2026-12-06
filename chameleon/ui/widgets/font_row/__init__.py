from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDoubleSpinBox, QFontComboBox, QHBoxLayout, QWidget

from ....models import FontSpec


class FontRow(QWidget):
    changed = Signal()

    def __init__(self, monospace_only: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.family_combo = QFontComboBox()
        if monospace_only:
            self.family_combo.setFontFilters(QFontComboBox.FontFilter.MonospacedFonts)
        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(4, 72)
        self.size_spin.setSingleStep(0.5)
        self.size_spin.setDecimals(1)
        self.size_spin.setSuffix(" pt")
        layout.addWidget(self.family_combo, 1)
        layout.addWidget(self.size_spin)
        self.family_combo.currentFontChanged.connect(lambda _font: self.changed.emit())
        self.size_spin.valueChanged.connect(lambda _value: self.changed.emit())

    def set_font(self, font: FontSpec) -> None:
        self.blockSignals(True)
        self.family_combo.blockSignals(True)
        self.size_spin.blockSignals(True)
        self.family_combo.setCurrentFont(QFont(font.family))
        self.family_combo.setEditText(font.family)
        self.size_spin.setValue(font.size)
        self.family_combo.blockSignals(False)
        self.size_spin.blockSignals(False)
        self.blockSignals(False)

    def spec(self) -> FontSpec:
        return FontSpec(self.family_combo.currentText().strip() or self.family_combo.currentFont().family(), self.size_spin.value())
