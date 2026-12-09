from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ......models import ColorSchemeEntry, CustomScheme
from ......serialization.custom_scheme_codec import MINIMUM_OPACITY
from .....context import UiContext
from .....scheme_palette import SchemeColors
from .....widgets import ChoiceCombo, ColorButton, MockWindow

COLOR_ROLES: tuple[tuple[str, str, str], ...] = (
    ("background", "Background", "Windows and dialogs"),
    ("surface", "Surface", "Lists, text fields, cards and menus"),
    ("header", "Header bar", "Title bars, toolbars and sidebars"),
    ("text", "Text", "Text and symbols everywhere"),
)


class CustomSchemeEditor(QDialog):
    """Designs one color scheme for the whole desktop from four colors, starting from any existing scheme. Given a
    custom scheme it edits that one; given any other scheme (base) it starts a new custom scheme from its colors."""

    def __init__(self, context: UiContext, existing: CustomScheme | None, base: ColorSchemeEntry | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.context = context
        self.existing = existing
        self.saved: CustomScheme | None = None
        self.setWindowTitle("Edit color scheme" if existing else "New color scheme")
        self.setMinimumSize(900, 580)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(20)
        layout.addLayout(self.build_form(), 1)
        self.preview = MockWindow(context, "Files")
        layout.addWidget(self.preview)
        self.load(existing, base)

    def build_form(self) -> QVBoxLayout:
        column = QVBoxLayout()
        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.name = QLineEdit()
        self.name.setPlaceholderText("My scheme")
        form.addRow("Name", self.name)
        self.start = ChoiceCombo()
        self.start.set_choices(self.start_choices())
        self.start.value_changed.connect(self.start_from)
        form.addRow("Start from", self.start)
        self.buttons: dict[str, ColorButton] = {}
        self.hex_labels: dict[str, QLabel] = {}
        for role, label, hint in COLOR_ROLES:
            form.addRow(label, self.color_row(role, hint))
        self.opacity = self.slider_row(form, "Window opacity", MINIMUM_OPACITY, 100, 100, "%")
        self.blur = self.slider_row(form, "Blur", 0, 100, 0, "")
        self.opacity.valueChanged.connect(lambda _value: self.blur.setEnabled(self.opacity.value() < 100))
        column.addLayout(form)
        glass = QLabel("Below 100%, GTK and Qt windows let the desktop show through their backgrounds, blurred as much as "
                       "the Blur slider says; text stays solid.")
        glass.setWordWrap(True)
        glass.setObjectName("sectionCaption")
        column.addWidget(glass)
        note = QLabel("The accent color is shared by every scheme and set on the Accent Color page.")
        note.setWordWrap(True)
        note.setObjectName("sectionCaption")
        column.addWidget(note)
        column.addStretch(1)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.save)
        actions.rejected.connect(self.reject)
        column.addWidget(actions)
        return column

    def color_row(self, role: str, hint: str) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        button = ColorButton("#000000")
        button.color_changed.connect(lambda _color: self.refresh_preview())
        hex_label = QLabel()
        hex_label.setMinimumWidth(70)
        caption = QLabel(hint)
        caption.setObjectName("sectionCaption")
        caption.setWordWrap(True)
        caption.setMinimumWidth(170)
        row.addWidget(button)
        row.addWidget(hex_label)
        row.addWidget(caption, 1)
        self.buttons[role] = button
        self.hex_labels[role] = hex_label
        return holder

    def slider_row(self, form: QFormLayout, label: str, lowest: int, highest: int, value: int, unit: str) -> QSlider:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(lowest, highest)
        slider.setPageStep(10)
        reading = QLabel()
        reading.setMinimumWidth(44)
        slider.valueChanged.connect(lambda number: reading.setText(f"{number}{unit}"))
        slider.setValue(value)
        reading.setText(f"{value}{unit}")
        row.addWidget(slider, 1)
        row.addWidget(reading)
        form.addRow(label, holder)
        return slider

    def start_choices(self) -> list[tuple[str, str]]:
        return [(entry.name, entry.identifier) for entry in self.context.catalog.color_schemes.available()]

    def load(self, existing: CustomScheme | None, base: ColorSchemeEntry | None) -> None:
        if existing is None:
            start = base.identifier if base is not None else "adwaita:dark"
            self.start.set_value(start)
            self.start_from(start)
            if base is not None:
                self.name.setText(f"{base.name} (custom)")
            self.blur.setEnabled(False)
            return
        self.name.setText(existing.name)
        self.opacity.setValue(existing.opacity)
        self.blur.setValue(existing.blur)
        self.blur.setEnabled(existing.translucent)
        for role in self.buttons:
            self.buttons[role].set_color(getattr(existing, role))
        self.refresh_preview()

    def start_from(self, value: str) -> None:
        colors = self.context.catalog.color_schemes.find(value).colors
        for role in self.buttons:
            self.buttons[role].set_color(getattr(colors, role))
        self.refresh_preview()

    def colors(self) -> dict[str, str]:
        return {role: button.color for role, button in self.buttons.items()}

    def refresh_preview(self) -> None:
        colors = self.colors()
        for role, label in self.hex_labels.items():
            label.setText(colors[role])
        draft = CustomScheme(self.name.text() or "Preview", "preview", colors["background"], colors["surface"], colors["header"], colors["text"])
        appearance = self.context.draft.appearance
        preview_colors: SchemeColors = self.context.scheme_palette.custom(appearance, draft)
        self.preview.show_appearance(preview_colors, appearance, self.context.synchronization.custom_scheme_icon_theme(appearance, draft))

    def save(self) -> None:
        colors = self.colors()
        action = self.context.actions.save_custom_scheme
        opacity, blur = self.opacity.value(), self.blur.value()
        saved = self.context.error_reporter.run(
            self, lambda: action.execute(self.name.text(), replacing=self.existing, opacity=opacity, blur=blur if opacity < 100 else 0, **colors)
        )
        if saved is not None:
            self.saved = saved
            self.accept()
