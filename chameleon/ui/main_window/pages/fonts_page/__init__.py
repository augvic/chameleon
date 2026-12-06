from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from .....models import AppFont, FontSpec
from ....context import UiContext
from ....widgets import ChoiceCombo, FontRow, FormSection, PageScaffold

ANTIALIASING: list[tuple[str, str]] = [("Grayscale", "grayscale"), ("Subpixel (RGB)", "rgba"), ("None", "none")]
HINTING: list[tuple[str, str]] = [("Slight", "slight"), ("Medium", "medium"), ("Full", "full"), ("None", "none")]
FONT_ROLES: tuple[tuple[str, str, bool], ...] = (
    ("interface", "Interface", False),
    ("document", "Documents", False),
    ("monospace", "Monospace", True),
    ("window_title", "Window titles", False),
)


class FontsPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__("Fonts", "System fonts, scaling and rendering, plus fonts for applications that keep their own.")
        self.context = context
        self.build_system_fonts()
        self.build_rendering()
        self.build_app_fonts()
        self.finish()
        self.refresh()

    def build_system_fonts(self) -> None:
        section = FormSection("System fonts")
        self.rows: dict[str, FontRow] = {}
        for field, label, monospace in FONT_ROLES:
            row = FontRow(monospace)
            row.changed.connect(lambda chosen=field: self.update_font(chosen))
            self.rows[field] = row
            section.add_row(label, row)
        self.add(section)

    def build_rendering(self) -> None:
        section = FormSection("Scaling and rendering", "Text scaling enlarges text only. Use your compositor's display scaling for everything else.")
        self.scaling = QDoubleSpinBox()
        self.scaling.setRange(0.5, 3.0)
        self.scaling.setSingleStep(0.05)
        self.scaling.setSuffix(" ×")
        self.scaling.valueChanged.connect(self.update_scaling)
        section.add_row("Text scaling", self.scaling)
        self.antialiasing = ChoiceCombo()
        self.antialiasing.set_choices(ANTIALIASING)
        self.antialiasing.value_changed.connect(lambda value: self.update_rendering("antialiasing", value))
        section.add_row("Antialiasing", self.antialiasing)
        self.hinting = ChoiceCombo()
        self.hinting.set_choices(HINTING)
        self.hinting.value_changed.connect(lambda value: self.update_rendering("hinting", value))
        section.add_row("Hinting", self.hinting)
        self.add(section)

    def build_app_fonts(self) -> None:
        section = FormSection("Application fonts", "Terminals that ignore the system monospace font. Chameleon writes a marked block into their config files.")
        holder = QWidget()
        self.app_rows = QVBoxLayout(holder)
        self.app_rows.setContentsMargins(0, 0, 0, 0)
        section.add_wide(holder)
        add_button = QPushButton("Add application font")
        add_button.clicked.connect(self.add_app_font)
        section.add_wide(add_button)
        self.add(section)

    def refresh(self) -> None:
        fonts = self.context.draft.appearance.fonts
        for field, row in self.rows.items():
            row.set_font(getattr(fonts, field))
        self.scaling.blockSignals(True)
        self.scaling.setValue(fonts.scaling)
        self.scaling.blockSignals(False)
        self.antialiasing.set_value(fonts.antialiasing)
        self.hinting.set_value(fonts.hinting)
        self.rebuild_app_rows()

    def rebuild_app_rows(self) -> None:
        while self.app_rows.count():
            item = self.app_rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        for index, app_font in enumerate(self.context.draft.appearance.fonts.app_fonts):
            self.app_rows.addWidget(self.app_row(index, app_font))

    def app_row(self, index: int, app_font: AppFont) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        application = ChoiceCombo()
        application.set_choices([(name, name) for name in self.context.backends.app_fonts.supported()])
        application.set_value(app_font.application)
        font_row = FontRow(monospace_only=True)
        font_row.set_font(app_font.font)
        remove = QPushButton("Remove")
        layout.addWidget(application)
        layout.addWidget(font_row, 1)
        layout.addWidget(remove)
        application.value_changed.connect(lambda name: self.update_app_font(index, name, font_row.spec()))
        font_row.changed.connect(lambda: self.update_app_font(index, application.value(), font_row.spec()))
        remove.clicked.connect(lambda: self.remove_app_font(index))
        return holder

    def update_font(self, field: str) -> None:
        setattr(self.context.draft.appearance.fonts, field, self.rows[field].spec())
        self.context.draft.mark_changed()

    def update_scaling(self, value: float) -> None:
        self.context.draft.appearance.fonts.scaling = round(value, 2)
        self.context.draft.mark_changed()

    def update_rendering(self, field: str, value: str) -> None:
        setattr(self.context.draft.appearance.fonts, field, value)
        self.context.draft.mark_changed()

    def add_app_font(self) -> None:
        monospace = self.context.draft.appearance.fonts.monospace
        used = {app_font.application for app_font in self.context.draft.appearance.fonts.app_fonts}
        free = [name for name in self.context.backends.app_fonts.supported() if name not in used]
        application = free[0] if free else self.context.backends.app_fonts.supported()[0]
        self.context.draft.appearance.fonts.app_fonts.append(AppFont(application, FontSpec(monospace.family, monospace.size)))
        self.rebuild_app_rows()
        self.context.draft.mark_changed()

    def update_app_font(self, index: int, application: str, font: FontSpec) -> None:
        self.context.draft.appearance.fonts.app_fonts[index] = AppFont(application, font)
        self.context.draft.mark_changed()

    def remove_app_font(self, index: int) -> None:
        del self.context.draft.appearance.fonts.app_fonts[index]
        self.rebuild_app_rows()
        self.context.draft.mark_changed()
