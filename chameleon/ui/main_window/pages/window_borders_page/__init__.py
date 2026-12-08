from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy

from ....context import UiContext
from ....widgets import FormSection, GradientRow, PageScaffold


class WindowBordersPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Window Borders",
            "Border colors drawn by the Tiling My Gnome extension. One color gives a solid border; several make a gradient.",
        )
        self.context = context
        self.available = context.backends.tiling_my_gnome.is_available()
        if not self.available:
            notice = QLabel("Tiling My Gnome is not installed for this user, so these colors are only saved in the profile.")
            notice.setWordWrap(True)
            notice.setObjectName("pageCaption")
            self.add(notice)
        self.focused = self.build_section("Focused window", "The window you are typing in.", "focused")
        self.unfocused = self.build_section("Other windows", "Every window that is not focused.", "unfocused")
        self.finish()
        self.refresh()

    def build_section(self, title: str, description: str, field: str) -> GradientRow:
        section = FormSection(
            title,
            f"{description} Click a color to change it, right-click it to remove it. With no colors, the extension keeps its own.",
        )
        row = GradientRow()
        row.colors_changed.connect(lambda colors, name=field: self.choose(name, colors))
        section.add_row("Colors", row)
        accent = QPushButton("Use the accent color")
        accent.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        accent.clicked.connect(lambda _checked=False, name=field: self.use_accent(name))
        section.add_row("", accent)
        self.add(section)
        return row

    def refresh(self) -> None:
        borders = self.context.draft.appearance.window_borders
        self.focused.set_colors(borders.focused)
        self.unfocused.set_colors(borders.unfocused)

    def use_accent(self, field: str) -> None:
        colors = [self.context.draft.appearance.colors.accent]
        self.choose(field, colors)
        self.refresh()

    def choose(self, field: str, colors: list[str]) -> None:
        setattr(self.context.draft.appearance.window_borders, field, list(colors))
        self.context.draft.mark_changed()
