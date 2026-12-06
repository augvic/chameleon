from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QWidget

from .....models import CustomScheme
from ....context import UiContext
from ....widgets import ChoiceCombo, FormSection, PageScaffold
from .custom_scheme_editor import CustomSchemeEditor

ADWAITA_SCHEMES: list[tuple[str, str]] = [("Light", "light"), ("Dark", "dark")]
CUSTOM_LABEL = "  (Custom)"


class ColorSchemesPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Color Schemes",
            "Choose a color scheme for each toolkit. Chameleon sets up the themes, styles and colors behind it so every app stays consistent with your accent color.",
        )
        self.context = context
        self.build_gtk_section()
        self.build_qt_section()
        self.build_custom_section()
        self.finish()
        self.refresh()

    def build_gtk_section(self) -> None:
        section = FormSection("GTK", "GNOME and GTK apps (GTK 2, 3, 4 and libadwaita), and the desktop itself.")
        self.gtk = ChoiceCombo()
        self.gtk.value_changed.connect(lambda value: self.update_scheme("gtk_color_scheme", value))
        section.add_row("Color scheme", self.gtk)
        self.add(section)

    def build_qt_section(self) -> None:
        section = FormSection(
            "Qt",
            "KDE and other Qt apps (Qt 5 and Qt 6). Schemes from Kvantum also switch Qt to the matching Kvantum theme.",
        )
        self.qt = ChoiceCombo()
        self.qt.value_changed.connect(lambda value: self.update_scheme("qt_color_scheme", value))
        section.add_row("Color scheme", self.qt)
        self.platform_notice = QLabel()
        self.platform_notice.setWordWrap(True)
        self.platform_notice.setObjectName("notice")
        section.add_wide(self.platform_notice)
        self.add(section)

    def build_custom_section(self) -> None:
        section = FormSection(
            "Custom schemes",
            "Design your own scheme from four colors. Each one works for both GTK and Qt and shows up in both lists above.",
        )
        self.custom_list = QListWidget()
        self.custom_list.setMinimumHeight(96)
        self.custom_list.itemDoubleClicked.connect(lambda _item: self.edit_scheme())
        section.add_wide(self.custom_list)
        section.add_wide(self.buttons(("New scheme…", self.new_scheme), ("Edit…", self.edit_scheme), ("Delete", self.delete_scheme)))
        self.add(section)

    def buttons(self, *specifications: tuple[str, Callable[[], None]]) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        for label, handler in specifications:
            button = QPushButton(label)
            button.clicked.connect(handler)
            layout.addWidget(button)
        layout.addStretch(1)
        return holder

    def custom_schemes(self) -> list[CustomScheme]:
        return self.context.catalog.custom_schemes.available()

    def gtk_choices(self) -> list[tuple[str, str]]:
        return ADWAITA_SCHEMES + [(scheme.name + CUSTOM_LABEL, scheme.identifier) for scheme in self.custom_schemes()]

    def qt_choices(self) -> list[tuple[str, str]]:
        catalog = self.context.catalog
        kvantum = set(catalog.kvantum_themes.available()) if catalog.kvantum_themes.style_installed() else set()
        custom = {scheme.kde_name: scheme.name for scheme in self.custom_schemes()}
        choices: list[tuple[str, str]] = []
        for name in catalog.kde_color_schemes.available():
            if name in custom:
                choices.append((custom[name] + CUSTOM_LABEL, name))
            else:
                choices.append((f"{name}  (Kvantum)" if name in kvantum else name, name))
        return choices

    def refresh(self) -> None:
        themes = self.context.draft.appearance.themes
        self.gtk.set_choices(self.gtk_choices())
        self.qt.set_choices(self.qt_choices())
        self.gtk.set_value(themes.gtk_color_scheme)
        self.qt.set_value(themes.qt_color_scheme)
        self.custom_list.clear()
        for scheme in self.custom_schemes():
            item = QListWidgetItem(scheme.name)
            item.setData(Qt.ItemDataRole.UserRole, scheme.slug)
            self.custom_list.addItem(item)
        self.refresh_platform_notice()

    def refresh_platform_notice(self) -> None:
        wanted = self.context.synchronization.toolkits(self.context.draft.appearance).qt_platform_theme
        running = self.context.configuration.session_qt_platform_theme
        self.platform_notice.setVisible(wanted != running)
        self.platform_notice.setText("Qt apps follow this setting after you apply and then log out and back in once.")

    def update_scheme(self, field: str, value: str) -> None:
        setattr(self.context.draft.appearance.themes, field, value)
        self.context.draft.mark_changed()

    def selected_scheme(self) -> CustomScheme | None:
        item = self.custom_list.currentItem()
        if item is None:
            return None
        return self.context.catalog.custom_schemes.find(str(item.data(Qt.ItemDataRole.UserRole)))

    def new_scheme(self) -> None:
        self.open_editor(None)

    def edit_scheme(self) -> None:
        scheme = self.selected_scheme()
        if scheme is not None:
            self.open_editor(scheme)

    def open_editor(self, scheme: CustomScheme | None) -> None:
        editor = CustomSchemeEditor(self.context, scheme, self)
        if not editor.exec() or editor.saved is None:
            return
        if editor.use_now.isChecked():
            themes = self.context.draft.appearance.themes
            themes.gtk_color_scheme = editor.saved.identifier
            themes.qt_color_scheme = editor.saved.kde_name
        self.refresh()
        self.context.draft.mark_changed()

    def delete_scheme(self) -> None:
        scheme = self.selected_scheme()
        if scheme is None:
            return
        answer = QMessageBox.question(self, "Delete color scheme", f"Delete the color scheme “{scheme.name}”?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        dark = self.context.synchronization.toolkits(self.context.draft.appearance).gtk_dark
        themes = self.context.draft.appearance.themes
        if themes.gtk_color_scheme == scheme.identifier:
            themes.gtk_color_scheme = "dark" if dark else "light"
        if themes.qt_color_scheme == scheme.kde_name:
            themes.qt_color_scheme = "BreezeDark" if dark else "BreezeLight"
        self.context.error_reporter.run(self, lambda: self.context.actions.delete_custom_scheme.execute(scheme))
        self.refresh()
        self.context.draft.mark_changed()
