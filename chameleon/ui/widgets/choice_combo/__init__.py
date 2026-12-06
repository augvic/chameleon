from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QWidget


MAX_VISIBLE_ITEMS = 12
# Matches the item padding and the list's own padding in the application style sheet.
POPUP_ITEM_PADDING = 2 * 8 + 2 * 4 + 12


class ChoiceCombo(QComboBox):
    """A combo box of (label, value) pairs that keeps unknown current values visible instead of dropping them."""

    value_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMaxVisibleItems(MAX_VISIBLE_ITEMS)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        self.currentIndexChanged.connect(self.emit_value)

    def showPopup(self) -> None:
        """The list opens at least as wide as its longest option, whatever the width of the box itself."""
        metrics = self.view().fontMetrics()
        widest = max((metrics.horizontalAdvance(self.itemText(index)) for index in range(self.count())), default=0)
        scroll_bar = self.view().verticalScrollBar().sizeHint().width() if self.count() > self.maxVisibleItems() else 0
        self.view().setMinimumWidth(widest + POPUP_ITEM_PADDING + scroll_bar)
        super().showPopup()

    def set_choices(self, choices: list[tuple[str, str]]) -> None:
        current = self.value()
        self.blockSignals(True)
        self.clear()
        for label, value in choices:
            self.addItem(label, value)
        self.blockSignals(False)
        self.set_value(current)

    def value(self) -> str:
        data = self.currentData()
        return data if isinstance(data, str) else ""

    def set_value(self, value: str) -> None:
        self.blockSignals(True)
        index = self.findData(value)
        if index < 0 and value:
            self.addItem(f"{value} (not installed)", value)
            index = self.count() - 1
        self.setCurrentIndex(max(index, 0))
        self.blockSignals(False)

    def emit_value(self, _index: int) -> None:
        self.value_changed.emit(self.value())
