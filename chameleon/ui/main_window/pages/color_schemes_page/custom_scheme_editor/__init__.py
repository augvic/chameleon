from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from ......models import CustomScheme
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
    """Designs one color scheme for GTK and Qt from four colors, starting from any existing scheme."""

    def __init__(self, context: UiContext, existing: CustomScheme | None, parent: QWidget | None = None) -> None:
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
        self.load(existing)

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
        column.addLayout(form)
        self.use_now = QCheckBox("Use this scheme for GTK and Qt")
        self.use_now.setChecked(True)
        column.addWidget(self.use_now)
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

    def start_choices(self) -> list[tuple[str, str]]:
        schemes = self.context.catalog.kde_color_schemes.available()
        return [("Adwaita Light", "adwaita:light"), ("Adwaita Dark", "adwaita:dark")] + [(name, name) for name in schemes]

    def load(self, existing: CustomScheme | None) -> None:
        if existing is None:
            self.start.set_value("adwaita:dark")
            self.start_from("adwaita:dark")
            return
        self.name.setText(existing.name)
        self.use_now.setChecked(False)
        for role in self.buttons:
            self.buttons[role].set_color(getattr(existing, role))
        self.refresh_preview()

    def start_from(self, value: str) -> None:
        palette = self.context.scheme_palette
        appearance = self.context.draft.appearance
        if value.startswith("adwaita:"):
            colors = palette.gtk(appearance, value == "adwaita:dark")
        else:
            colors = palette.qt(appearance, value, self.context.catalog.kde_color_schemes.is_dark(value))
        for role, color in (("background", colors.window), ("surface", colors.base), ("header", colors.header), ("text", colors.window_text)):
            self.buttons[role].set_color(color)
        self.refresh_preview()

    def colors(self) -> dict[str, str]:
        return {role: button.color for role, button in self.buttons.items()}

    def refresh_preview(self) -> None:
        colors = self.colors()
        for role, label in self.hex_labels.items():
            label.setText(colors[role])
        draft = CustomScheme(self.name.text() or "Preview", "preview", **colors)
        appearance = self.context.draft.appearance
        preview_colors: SchemeColors = self.context.scheme_palette.custom(appearance, draft)
        self.preview.show_appearance(preview_colors, appearance, self.context.synchronization.custom_scheme_icon_theme(appearance, draft))

    def save(self) -> None:
        colors = self.colors()
        action = self.context.actions.save_custom_scheme
        saved = self.context.error_reporter.run(self, lambda: action.execute(self.name.text(), replacing=self.existing, **colors))
        if saved is not None:
            self.saved = saved
            self.accept()
