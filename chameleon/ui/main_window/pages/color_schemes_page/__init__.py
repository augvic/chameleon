from PySide6.QtWidgets import QLabel

from ....context import UiContext
from ....widgets import ChoiceCombo, FormSection, PageScaffold

COLOR_SCHEMES: list[tuple[str, str]] = [("Light", "light"), ("Dark", "dark")]


class ColorSchemesPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Color Schemes",
            "Choose a color scheme for each toolkit. Chameleon sets up the themes, styles and colors behind it so every app stays consistent with your accent color.",
        )
        self.context = context
        self.build_gtk_section()
        self.build_qt_section()
        self.finish()
        self.refresh()

    def build_gtk_section(self) -> None:
        section = FormSection("GTK", "GNOME and GTK apps (GTK 2, 3, 4 and libadwaita), and the desktop itself.")
        self.gtk = ChoiceCombo()
        self.gtk.set_choices(COLOR_SCHEMES)
        self.gtk.value_changed.connect(lambda value: self.update_scheme("gtk_color_scheme", value))
        section.add_row("Color scheme", self.gtk)
        self.add(section)

    def build_qt_section(self) -> None:
        section = FormSection(
            "Qt",
            "KDE and other Qt apps (Qt 5 and Qt 6). Schemes from Kvantum also switch Qt to the matching Kvantum theme.",
        )
        self.qt = ChoiceCombo()
        self.qt.set_choices(self.qt_choices())
        self.qt.value_changed.connect(lambda value: self.update_scheme("qt_color_scheme", value))
        section.add_row("Color scheme", self.qt)
        self.platform_notice = QLabel()
        self.platform_notice.setWordWrap(True)
        self.platform_notice.setObjectName("notice")
        section.add_wide(self.platform_notice)
        self.add(section)

    def qt_choices(self) -> list[tuple[str, str]]:
        kvantum = set(self.context.catalog.kvantum_themes.available()) if self.context.catalog.kvantum_themes.style_installed() else set()
        return [(f"{name}  (Kvantum)" if name in kvantum else name, name) for name in self.context.catalog.kde_color_schemes.available()]

    def refresh(self) -> None:
        themes = self.context.draft.appearance.themes
        self.gtk.set_value(themes.gtk_color_scheme)
        self.qt.set_value(themes.qt_color_scheme)
        self.refresh_platform_notice()

    def refresh_platform_notice(self) -> None:
        wanted = self.context.synchronization.toolkits(self.context.draft.appearance).qt_platform_theme
        running = self.context.configuration.session_qt_platform_theme
        self.platform_notice.setVisible(wanted != running)
        self.platform_notice.setText("Qt apps follow this setting after you apply and then log out and back in once.")

    def update_scheme(self, field: str, value: str) -> None:
        setattr(self.context.draft.appearance.themes, field, value)
        self.context.draft.mark_changed()
