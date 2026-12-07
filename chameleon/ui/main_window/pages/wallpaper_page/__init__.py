from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QImage, QShowEvent
from PySide6.QtWidgets import QLabel, QListView, QListWidget, QListWidgetItem

from ....context import UiContext
from ....widgets import ChoiceCombo, FormSection, ImageChoice, PageScaffold

FIT_CHOICES: list[tuple[str, str]] = [
    ("Fill (crop to the screen)", "zoom"),
    ("Fit (show the whole image)", "scaled"),
    ("Stretch", "stretched"),
    ("Center", "centered"),
    ("Tile", "wallpaper"),
    ("Span across monitors", "spanned"),
]
GALLERY_ICON = QSize(152, 86)
THUMBNAIL_WORKERS = 4
THUMBNAIL_POLL_MILLISECONDS = 60


class WallpaperPage(PageScaffold):
    def __init__(self, context: UiContext) -> None:
        super().__init__("Wallpaper", "The background of your desktop, lock screen and, when the login service supports it, the login screen.")
        self.context = context
        self.thumbnailer = context.thumbnailer
        self.build_desktop_section()
        self.build_lock_section()
        self.build_login_section()
        self.finish()
        self.workers = ThreadPoolExecutor(max_workers=THUMBNAIL_WORKERS, thread_name_prefix="thumbnails")
        self.pending: list[tuple[QListWidgetItem, Path, Future[QImage]]] = []
        self.loader = QTimer(self)
        self.loader.setInterval(THUMBNAIL_POLL_MILLISECONDS)
        self.loader.timeout.connect(self.collect_thumbnails)
        self.populate_gallery()
        self.refresh()

    def build_desktop_section(self) -> None:
        section = FormSection("Desktop")
        self.desktop = ImageChoice(self.thumbnailer, with_same_option=False)
        self.desktop.image_chosen.connect(lambda path: self.store_and_set("desktop", path))
        section.add_wide(self.desktop)
        self.gallery = QListWidget()
        self.gallery.setViewMode(QListView.ViewMode.IconMode)
        self.gallery.setIconSize(GALLERY_ICON)
        self.gallery.setResizeMode(QListView.ResizeMode.Adjust)
        self.gallery.setMovement(QListView.Movement.Static)
        self.gallery.setSpacing(6)
        self.gallery.setMinimumHeight(230)
        self.gallery.setUniformItemSizes(True)
        self.gallery.itemClicked.connect(self.choose_from_gallery)
        section.add_wide(self.gallery)
        self.fit = ChoiceCombo()
        self.fit.set_choices(FIT_CHOICES)
        self.fit.value_changed.connect(self.update_fit)
        section.add_row("Position", self.fit)
        self.add(section)

    def build_lock_section(self) -> None:
        section = FormSection("Lock screen", "Used by GNOME, KDE Plasma, hyprlock and swaylock.")
        self.lock_screen = ImageChoice(self.thumbnailer, with_same_option=True)
        self.lock_screen.image_chosen.connect(lambda path: self.store_and_set("lock_screen", path))
        self.lock_screen.same_toggled.connect(lambda same: self.set_same("lock_screen", same))
        section.add_wide(self.lock_screen)
        self.add(section)

    def build_login_section(self) -> None:
        manager = self.context.display_manager
        section = FormSection("Login screen", f"Login service: {manager.label}.")
        self.login_screen = ImageChoice(self.thumbnailer, with_same_option=True)
        self.login_screen.image_chosen.connect(lambda path: self.store_and_set("login_screen", path))
        self.login_screen.same_toggled.connect(lambda same: self.set_same("login_screen", same))
        follows = " It also takes your cursor and accent color." if manager.supports_appearance else ""
        if manager.supports_background:
            section.add_wide(self.login_screen)
            note = QLabel(
                f"Changes to the login screen ask for your administrator password, in the system's own prompt, unless you "
                f"allowed them in Profiles.{follows}"
            )
            note.setObjectName("sectionCaption")
        else:
            self.login_screen.hide()
            still = " Your cursor and accent color are still applied to it, with your administrator password unless you allowed it in Profiles." if manager.supports_appearance else ""
            note = QLabel(f"The login screen background can't be set here. {manager.reason}{still}")
            note.setObjectName("notice")
        note.setWordWrap(True)
        section.add_wide(note)
        self.add(section)

    def showEvent(self, event: QShowEvent) -> None:
        """The gallery is laid out while the page is still hidden; laying it out again once visible uses the real width."""
        super().showEvent(event)
        QTimer.singleShot(0, self.gallery.doItemsLayout)

    def populate_gallery(self) -> None:
        self.gallery.clear()
        self.pending = []
        for path in self.context.catalog.wallpapers.available():
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            item.setSizeHint(QSize(GALLERY_ICON.width() + 12, GALLERY_ICON.height() + 12))
            self.gallery.addItem(item)
            cached = self.thumbnailer.cached(path, GALLERY_ICON)
            if cached is not None:
                item.setIcon(QIcon(cached))
            else:
                self.pending.append((item, path, self.workers.submit(self.thumbnailer.decode, path, GALLERY_ICON)))
        if self.pending:
            self.loader.start()

    def collect_thumbnails(self) -> None:
        """Thumbnails are decoded on worker threads (some formats need an external thumbnailer) and shown as they finish."""
        still_running: list[tuple[QListWidgetItem, Path, Future[QImage]]] = []
        for item, path, future in self.pending:
            if future.done():
                item.setIcon(QIcon(self.thumbnailer.store(path, GALLERY_ICON, future.result())))
            else:
                still_running.append((item, path, future))
        self.pending = still_running
        if not self.pending:
            self.loader.stop()

    def refresh(self) -> None:
        wallpaper = self.context.draft.appearance.wallpaper
        self.desktop.show_image(wallpaper.desktop)
        self.lock_screen.show_image(wallpaper.lock_screen or wallpaper.desktop, same=not wallpaper.lock_screen)
        self.login_screen.show_image(wallpaper.login_screen or wallpaper.desktop, same=not wallpaper.login_screen)
        self.fit.set_value(wallpaper.fit)
        for row in range(self.gallery.count()):
            item = self.gallery.item(row)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == wallpaper.desktop:
                self.gallery.setCurrentItem(item)

    def choose_from_gallery(self, item: QListWidgetItem) -> None:
        self.set_image("desktop", str(item.data(Qt.ItemDataRole.UserRole)))

    def store_and_set(self, field: str, path: str) -> None:
        stored = self.context.error_reporter.run(self, lambda: self.context.actions.store_wallpaper.execute(Path(path)))
        if stored is not None:
            self.set_image(field, str(stored))
            if not self.context.catalog.wallpapers.is_known(Path(path)):
                self.populate_gallery()

    def set_image(self, field: str, path: str) -> None:
        setattr(self.context.draft.appearance.wallpaper, field, path)
        self.refresh()
        self.context.draft.mark_changed()

    def set_same(self, field: str, same: bool) -> None:
        wallpaper = self.context.draft.appearance.wallpaper
        setattr(wallpaper, field, "" if same else wallpaper.desktop)
        self.refresh()
        self.context.draft.mark_changed()

    def update_fit(self, value: str) -> None:
        self.context.draft.appearance.wallpaper.fit = value
        self.context.draft.mark_changed()
