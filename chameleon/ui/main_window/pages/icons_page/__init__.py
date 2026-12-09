from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from ....context import UiContext
from ....icon_samples import RECOLORABLE_PREFIXES, SAMPLE_ICONS
from ....widgets import FormSection, IconGrid, PageScaffold


class IconsPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__(
            "Icons",
            "The icon theme for applications, files and the desktop. Themes that come in light and dark variants are listed once: "
            "Chameleon uses the variant that suits each color scheme. Folders take the color chosen on the Accent Color page in any SVG icon theme.",
        )
        self.context = context
        theme_section = FormSection("Icon theme")
        self.themes = QListWidget()
        self.themes.setIconSize(QSize(32, 32))
        self.themes.setMinimumHeight(260)
        self.themes.currentItemChanged.connect(self.choose_theme)
        theme_section.add_wide(self.themes)
        self.samples = IconGrid()
        theme_section.add_wide(self.samples)
        self.add(theme_section)
        self.finish()
        self.populate()
        self.refresh()
        context.draft.changed.connect(self.render_samples)

    def populate(self) -> None:
        self.themes.blockSignals(True)
        self.themes.clear()
        lookup = self.context.catalog.icon_lookup
        for family in self.context.catalog.icon_families.available():
            item = QListWidgetItem(family.name)
            item.setData(Qt.ItemDataRole.UserRole, family.name)
            if len(family.members) > 1:
                item.setToolTip("Variants: " + ", ".join(family.members))
            path = lookup.find(family.light, ("folder",), 32)
            if path is not None:
                item.setIcon(QIcon(str(path)))
            self.themes.addItem(item)
        self.themes.blockSignals(False)

    def refresh(self) -> None:
        family = self.context.catalog.icon_families.family_name(self.context.draft.appearance.icons.theme)
        self.themes.blockSignals(True)
        for row in range(self.themes.count()):
            item = self.themes.item(row)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == family:
                self.themes.setCurrentRow(row)
        self.themes.blockSignals(False)
        self.render_samples()

    def render_samples(self) -> None:
        # The samples show the variant GTK apps will use with the chosen GTK color scheme.
        theme = self.context.synchronization.toolkits(self.context.draft.appearance).gtk_icon_theme
        accent = self.context.draft.appearance.colors.accent
        factory = self.context.pixmap_factory
        pixmaps: list[tuple[str, QPixmap]] = []
        for label, names in SAMPLE_ICONS:
            path = self.context.catalog.icon_lookup.find(theme, names, 48) if theme else None
            if path is not None and path.suffix == ".svg" and path.name.startswith(RECOLORABLE_PREFIXES):
                pixmaps.append((label, factory.recolored_svg(path, accent, 48)))
            else:
                pixmaps.append((label, factory.icon_file(path, 48)))
        self.samples.set_pixmaps(pixmaps)

    def choose_theme(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        self.context.draft.appearance.icons.theme = str(current.data(Qt.ItemDataRole.UserRole))
        self.context.draft.mark_changed()
