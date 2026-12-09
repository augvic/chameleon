from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy

from ....context import UiContext
from ....widgets import FormSection, GradientRow, PageScaffold


class WindowBordersPage(PageScaffold):
    """Window border colors, drawn by whatever draws borders where Chameleon runs: the Tiling My Gnome extension on
    GNOME, Hyprland itself on Hyprland. Elsewhere they are only kept in the profile, for when it is used there."""

    def __init__(self, context: UiContext) -> None:
        desktop = context.desktop
        if desktop.is_any("hyprland"):
            drawer, notice = "Hyprland", ""
        elif desktop.is_any("gnome"):
            drawer = "the Tiling My Gnome extension"
            notice = "" if context.backends.tiling_my_gnome.is_available() else "Tiling My Gnome is not installed for this user, so these colors are only saved in the profile."
        else:
            drawer, notice = "Tiling My Gnome on GNOME and by Hyprland", "Window borders cannot be colored on this desktop yet, so these colors are only saved in the profile."
        super().__init__("Window Borders", f"Border colors drawn by {drawer}. One color gives a solid border; several make a gradient.")
        self.context = context
        if notice:
            label = QLabel(notice)
            label.setWordWrap(True)
            label.setObjectName("pageCaption")
            self.add(label)
        self.focused = self.build_section("Focused window", "The window you are typing in.", "focused")
        self.unfocused = self.build_section("Other windows", "Every window that is not focused.", "unfocused")
        self.finish()
        self.refresh()

    def build_section(self, title: str, description: str, field: str) -> GradientRow:
        section = FormSection(
            title,
            f"{description} Click a color to change it, right-click it to remove it. With no colors, borders keep their own.",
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
