import logging
import os
import signal
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QTimer, QVariantAnimation
from PySide6.QtGui import QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QApplication

from ...actions import Actions
from ...configuration import Configuration
from ...environment import CommandRunner
from ...errors import SafeError
from ...models import Appearance, ApplyReport, AppRelaunch, Desktop, ProfileEntry
from ...preferences import Preferences
from ...synchronization import Synchronization
from ..thumbnailer import Thumbnailer
from ..reopen_prompt import ReopenPrompt
from ..screen_fade import ScreenFade
from .desktop_style import DesktopStyle
from .switcher_keys import SwitcherKeys
from ..profile_switch_events import ProfileSwitchEvents
from .switcher_service import ACTIVATION_TOKEN, SwitcherService
from .switcher_tray import SwitcherTray
from .switcher_window import THUMBNAIL_SIZE, SwitcherCard, SwitcherWindow

logger = logging.getLogger(__name__)
FADE_OUT_MILLISECONDS = 140
VEIL_IN_MILLISECONDS = 320
VEIL_OUT_MILLISECONDS = 600
MINIMUM_VEIL_SECONDS = 0.35
# GNOME Shell cross-fades a new wallpaper for about a second; it finishes behind the black veil.
WALLPAPER_SETTLE_SECONDS = 1.1
# The desktop shell and open apps redraw in their new colors shortly after the settings change.
DESKTOP_SETTLE_SECONDS = 0.5
# Never leave the screen dark for long, even if applying the profile hangs.
APPLY_TIMEOUT_SECONDS = 12.0
WAIT_POLL_MILLISECONDS = 16
APPLY_POLL_MILLISECONDS = 40
BACKDROP_LEVEL = 0.45
# Applied apart, before the fade, when it needs the administrator password.
LOGIN_SCREEN = frozenset({"login_screen"})
THUMBNAIL_WORKERS = 3
StepFunction = Callable[[float], None]
FinishFunction = Callable[[], None]


@dataclass(frozen=True)
class SwitcherProfile:
    entry: ProfileEntry
    appearance: Appearance


class ProfileSwitcher:
    """The resident profile switcher, as quick as Alt+Tab: it stays running with profiles and thumbnails ready, so
    each press of the shortcut only has to show the layer and move to the next profile. It waits for a choice: a click
    on a card, Enter or releasing the shortcut keys after cycling applies it; Esc or a click elsewhere cancels.

    Switching never shows anything half done: the whole screen first fades to black, and only then is the profile
    applied, so panels and apps reload unseen; once everything has settled, the screen fades back in, finished. On
    GNOME the fade goes through the monitors' gamma (the only way to darken the top bar too); elsewhere the switcher
    layer covers the whole screen, panels included, from the moment it opens."""

    def __init__(
        self,
        configuration: Configuration,
        desktop: Desktop,
        command_runner: CommandRunner,
        actions: Actions,
        preferences: Preferences,
        synchronization: Synchronization,
        thumbnailer: Thumbnailer,
    ) -> None:
        self.configuration = configuration
        self.desktop_is_plasma = desktop.is_any("kde")
        self.command_runner = command_runner
        self.actions = actions
        self.preferences = preferences
        self.synchronization = synchronization
        self.thumbnailer = thumbnailer
        self.service = SwitcherService(configuration)
        self.events = ProfileSwitchEvents(configuration)
        self.applying_path = ""
        self.service.next_requested.connect(self.next_pressed)
        self.service.cancel_requested.connect(self.dismiss)
        self.service.confirm_requested.connect(self.commit)
        self.keys = SwitcherKeys(configuration, desktop, command_runner)
        self.fade = ScreenFade(configuration, command_runner)
        self.reopen_prompt = ReopenPrompt(actions.reopen_apps, preferences, synchronization)
        self.relaunches: list[AppRelaunch] = []
        self.desktop_style = DesktopStyle(command_runner)
        self.desktop_style.changed.connect(self.update_tray)
        # GNOME sends full-screen windows straight to the display, which drops their transparency.
        self.full_screen_layer = not desktop.is_any("gnome")
        self.fade_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="switcher-fade")
        self.waits: list[tuple[Future[None], FinishFunction]] = []
        self.wait_poll = QTimer()
        self.wait_poll.setInterval(WAIT_POLL_MILLISECONDS)
        self.wait_poll.timeout.connect(self.check_waits)
        # Python only handles signals while it runs, so the event loop wakes it now and then.
        self.signal_wakeup = QTimer()
        self.signal_wakeup.setInterval(500)
        self.signal_wakeup.timeout.connect(lambda: None)
        self.profiles: list[SwitcherProfile] = []
        self.windows: list[SwitcherWindow] = []
        self.selected = 0
        self.state = "hidden"
        # Backends left out of the switch's apply: the login screen when it was updated on its own before the fade.
        self.skipping: frozenset[str] = frozenset()
        self.animations: list[QVariantAnimation] = []
        self.apply_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="switch-profile")
        self.thumbnail_workers = ThreadPoolExecutor(max_workers=THUMBNAIL_WORKERS, thread_name_prefix="switcher-thumbnails")
        self.pending_thumbnails: dict[str, Future[QImage]] = {}
        self.applying: Future[ApplyReport] | None = None
        self.presses = 0
        self.opened_at = 0.0
        self.tray: SwitcherTray | None = None
        self.veil_shown_at = 0.0
        self.applied_at = 0.0
        self.settle_seconds = 0.0
        self.thumbnail_poll = QTimer()
        self.thumbnail_poll.setInterval(60)
        self.thumbnail_poll.timeout.connect(self.collect_thumbnails)
        self.apply_poll = QTimer()
        self.apply_poll.setInterval(APPLY_POLL_MILLISECONDS)
        self.apply_poll.timeout.connect(self.reveal_when_applied)

    def register(self) -> bool:
        return self.service.register()

    def ask_running_switcher(self) -> bool:
        return self.service.ask_running_switcher()

    def warm_up(self, application: QApplication) -> None:
        """Loads profiles and decodes their thumbnails ahead of time, so the first press already shows everything."""
        self.application = application
        # Leftovers of a switcher that crashed while showing would keep Esc and Enter from reaching other apps.
        self.keys.release()
        application.aboutToQuit.connect(self.keys.release_now)
        # The same for a screen left dark.
        if self.fade.detect():
            self.fade_worker.submit(self.fade.restore)
        application.aboutToQuit.connect(lambda: self.fade_worker.submit(self.fade.restore).result())
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, lambda _number, _frame: application.quit())
        self.signal_wakeup.start()
        self.profiles = self.load_profiles()
        for profile in self.profiles:
            self.request_thumbnail(profile.appearance.wallpaper.desktop)
        self.show_tray()

    def show_tray(self) -> None:
        if not SwitcherTray.isSystemTrayAvailable():
            logger.info("No system tray available; the switcher runs without an icon")
            return
        self.tray = SwitcherTray(
            self.open_chameleon,
            lambda: self.next_pressed(),
            self.application.quit,
        )
        self.update_tray()
        self.desktop_style.watch()
        self.tray.show()

    def update_tray(self) -> None:
        """The icon is drawn in the panel's ink: the desktop's own style when the portal tells it, else the color
        scheme of the current profile (GTK on GNOME and others, Qt inside Plasma)."""
        if self.tray is None:
            return
        panel_dark = self.desktop_style.panel_dark()
        if panel_dark is not None:
            self.tray.set_panel_dark(panel_dark)
            return
        current = next((profile for profile in self.profiles if str(profile.entry.path) == self.preferences.current_profile()), None)
        if current is None:
            self.tray.set_panel_dark(True)
            return
        toolkits = self.synchronization.toolkits(current.appearance)
        self.tray.set_panel_dark(toolkits.qt_dark if self.desktop_is_plasma else toolkits.gtk_dark)

    def open_chameleon(self) -> None:
        self.command_runner.spawn(list(self.configuration.launch_command))

    def load_profiles(self) -> list[SwitcherProfile]:
        profiles: list[SwitcherProfile] = []
        for entry in self.actions.list_profiles.execute():
            try:
                profiles.append(SwitcherProfile(entry, self.actions.load_profile.execute(entry)))
            except (OSError, SafeError):
                logger.warning("Skipping unreadable profile %s", entry.path)
        return profiles

    def request_thumbnail(self, wallpaper: str) -> None:
        if not wallpaper or wallpaper in self.pending_thumbnails or self.thumbnailer.cached(Path(wallpaper), THUMBNAIL_SIZE) is not None:
            return
        self.pending_thumbnails[wallpaper] = self.thumbnail_workers.submit(self.thumbnailer.decode, Path(wallpaper), THUMBNAIL_SIZE)
        self.thumbnail_poll.start()

    def collect_thumbnails(self) -> None:
        finished = [wallpaper for wallpaper, future in self.pending_thumbnails.items() if future.done()]
        for wallpaper in finished:
            self.thumbnailer.store(Path(wallpaper), THUMBNAIL_SIZE, self.pending_thumbnails.pop(wallpaper).result())
        if finished and self.state == "picking":
            self.refresh_cards()
        if not self.pending_thumbnails:
            self.thumbnail_poll.stop()

    def next_pressed(self, activation_token: str = "") -> None:
        logger.info("Switcher: shortcut received (state %s, activation token %s)", self.state, "yes" if activation_token else "no")
        if activation_token:
            # Qt's Wayland backend reads this when the next window is activated.
            os.environ[ACTIVATION_TOKEN] = activation_token
        if self.state == "hidden":
            self.opened_at = time.monotonic()
            self.presses = 1
            self.open()
        elif self.state == "picking":
            self.presses += 1
            self.move(1)

    def keys_released(self) -> None:
        """Letting go of the shortcut confirms only while cycling (pressed more than once, like holding Alt and
        tapping Tab); after a single press the switcher stays up so it can be seen."""
        if self.presses > 1:
            self.commit()

    def open(self) -> None:
        self.profiles = self.load_profiles()
        for profile in self.profiles:
            self.request_thumbnail(profile.appearance.wallpaper.desktop)
        self.selected = self.current_index()
        self.state = "picking"
        self.keys.grab()
        self.build_windows()
        if len(self.profiles) < 2:
            self.windows[0].message = "Save at least two profiles in Chameleon to switch between them."

    def current_index(self) -> int:
        """The switcher opens on the profile in use; pressing the shortcut again moves on from it."""
        current = self.preferences.current_profile()
        paths = [str(profile.entry.path) for profile in self.profiles]
        return paths.index(current) if current in paths else 0

    def is_current(self, profile: SwitcherProfile) -> bool:
        return str(profile.entry.path) == self.preferences.current_profile()

    def build_windows(self) -> None:
        primary = QGuiApplication.primaryScreen()
        cards = self.cards()
        for screen in QGuiApplication.screens():
            window = SwitcherWindow(screen, shows_cards=screen == primary)
            window.set_cards(cards, self.selected)
            window.next_requested.connect(lambda: self.move(1))
            window.previous_requested.connect(lambda: self.move(-1))
            window.commit_requested.connect(self.commit)
            window.keys_released.connect(self.keys_released)
            window.cancel_requested.connect(self.dismiss)
            window.card_clicked.connect(self.choose)
            window.card_hovered.connect(self.point_at)
            self.windows.append(window)
        self.windows.sort(key=lambda window: not window.shows_cards)
        self.windows[0].first_painted.connect(self.on_first_paint)
        # The first frame is already the visible switcher: window managers that wait for a window to draw before
        # revealing it (and the user) see the cards at once, instead of an empty layer fading in.
        self.set_levels(BACKDROP_LEVEL, 1.0, 0.0)
        self.show_windows()
        logger.info("Switcher: %d window(s) shown after %.0f ms", len(self.windows), (time.monotonic() - self.opened_at) * 1000)

    def show_windows(self) -> None:
        for window in self.windows:
            if self.full_screen_layer:
                window.showFullScreen()
            else:
                window.show()
        self.windows[0].activateWindow()
        self.windows[0].windowHandle().requestActivate()

    def on_first_paint(self) -> None:
        window = self.windows[0]
        logger.info(
            "Switcher: first frame after %.0f ms (focus %s, translucent %s)",
            (time.monotonic() - self.opened_at) * 1000,
            window.isActiveWindow(),
            window.windowHandle().format().alphaBufferSize() if window.windowHandle() else "?",
        )

    def cards(self) -> list[SwitcherCard]:
        return [self.card(profile) for profile in self.profiles]

    def refresh_cards(self) -> None:
        cards = self.cards()
        for window in self.windows:
            window.set_cards(cards, self.selected, recentre=False)

    def card(self, profile: SwitcherProfile) -> SwitcherCard:
        appearance = profile.appearance
        toolkits = self.synchronization.toolkits(appearance)
        scheme = toolkits.palette.name if toolkits.palette is not None else toolkits.kde_color_scheme
        wallpaper = appearance.wallpaper.desktop
        thumbnail = self.thumbnailer.cached(Path(wallpaper), THUMBNAIL_SIZE) if wallpaper else None
        return SwitcherCard(profile.entry.name, (scheme, "Dark" if toolkits.gtk_dark else "Light"), appearance.colors.accent, thumbnail or self.solid(toolkits.gtk_dark))

    def solid(self, dark: bool) -> QPixmap:
        pixmap = QPixmap(THUMBNAIL_SIZE)
        pixmap.fill(QGuiApplication.palette().dark().color() if dark else QGuiApplication.palette().light().color())
        return pixmap

    def move(self, step: int) -> None:
        if self.state != "picking" or len(self.profiles) < 2:
            return
        self.selected = (self.selected + step) % len(self.profiles)
        for window in self.windows:
            window.set_cards(window.cards, self.selected)

    def point_at(self, index: int) -> None:
        if self.state != "picking" or index == self.selected or index >= len(self.profiles):
            return
        self.selected = index
        for window in self.windows:
            window.set_cards(window.cards, self.selected, recentre=False)

    def choose(self, index: int) -> None:
        if self.state == "picking" and index < len(self.profiles):
            self.selected = index
            self.commit()

    def set_levels(self, backdrop: float, cards: float, veil: float) -> None:
        for window in self.windows:
            window.set_levels(backdrop, cards, veil)

    def animate(self, start: float, end: float, duration: int, step: StepFunction, finished: FinishFunction | None = None) -> None:
        animation = QVariantAnimation()
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setDuration(duration)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(lambda value: step(float(value)))
        animation.finished.connect(lambda: self.animations.remove(animation) if animation in self.animations else None)
        if finished is not None:
            animation.finished.connect(finished)
        self.animations.append(animation)
        animation.start()

    def commit(self) -> None:
        if self.state != "picking" or len(self.profiles) < 2:
            return
        # The profile in use can be chosen too: it is applied again, to bring back anything changed since.
        logger.info("Switcher: %s %s", "reapplying" if self.is_current(self.profiles[self.selected]) else "switching to", self.profiles[self.selected].entry.name)
        self.state = "switching"
        self.keys.release()
        profile = self.profiles[self.selected]
        self.skipping = frozenset()
        asked: list[bool] = []
        relaunches = self.reopen_prompt.choose(None, lambda: self.step_aside(asked)) if self.look_changes(profile) else []
        if relaunches is None:
            # The question was closed: the switch is cancelled, and the switcher, already put away, is gone.
            logger.info("Switcher: switching cancelled")
            self.close()
            return
        self.relaunches = relaunches
        if self.actions.update_login_screen.needs_password(profile.appearance):
            self.ask_login_screen_password(profile)
            return
        if asked:
            # The cards were put away for the question and do not come back.
            self.after_login_screen(profile)
            return
        self.fade_to_black(profile)

    def step_aside(self, asked: list[bool]) -> None:
        """Puts the switcher away so a question to the user is in plain sight."""
        asked.append(True)
        self.set_levels(0.0, 0.0, 0.0)
        for window in self.windows:
            window.hide()

    def look_changes(self, profile: SwitcherProfile) -> bool:
        """Whether open apps need reopening to show the profile. Reapplying the profile in use counts too: it is done
        to fix what did not take the look, apps included."""
        if self.is_current(profile):
            return True
        current = next((candidate for candidate in self.profiles if str(candidate.entry.path) == self.preferences.current_profile()), None)
        return current is None or self.reopen_prompt.look(current.appearance) != self.reopen_prompt.look(profile.appearance)

    def ask_login_screen_password(self, profile: SwitcherProfile) -> None:
        """The login screen needs the administrator password: the switcher steps aside so the system's password
        dialog is in plain sight, and fades to the new look once it is answered (or cancelled)."""
        # Nothing but the veil may show if the layer comes back: no cards, no backdrop.
        self.set_levels(0.0, 0.0, 0.0)
        for window in self.windows:
            window.hide()
        self.skipping = LOGIN_SCREEN
        self.when_done(self.apply_worker.submit(self.update_login_screen, profile), lambda: self.after_login_screen(profile))

    def update_login_screen(self, profile: SwitcherProfile) -> None:
        result = self.actions.update_login_screen.execute(profile.appearance)
        if not result.succeeded:
            logger.warning("Profile switch: the login screen was not updated: %s", result.message)

    def after_login_screen(self, profile: SwitcherProfile) -> None:
        """Straight from the desktop to black: the cards were put away for the password and do not come back."""
        if self.fade.available:
            self.when_done(self.fade_worker.submit(self.fade.down, VEIL_IN_MILLISECONDS / 1000), lambda: self.on_black(profile))
            return
        self.show_windows()
        self.animate(0.0, 1.0, VEIL_IN_MILLISECONDS, lambda value: self.set_levels(0.0, 0.0, value), lambda: self.on_black(profile))

    def fade_to_black(self, profile: SwitcherProfile) -> None:
        if self.fade.available:
            self.animate(1.0, 0.0, VEIL_IN_MILLISECONDS, lambda value: self.set_levels(BACKDROP_LEVEL, value, 0.0))
            self.when_done(self.fade_worker.submit(self.fade.down, VEIL_IN_MILLISECONDS / 1000), lambda: self.on_black(profile))
        else:
            self.animate(0.0, 1.0, VEIL_IN_MILLISECONDS, lambda value: self.set_levels(BACKDROP_LEVEL, 1.0 - value, value), lambda: self.on_black(profile))

    def on_black(self, profile: SwitcherProfile) -> None:
        """Nothing can be seen any more: now the profile is applied, and panels may vanish and reload freely."""
        for window in self.windows:
            if self.fade.available:
                window.hide()
            else:
                # Covers GNOME's top bar when the gamma fade is unavailable; opaque black is all full screen shows.
                window.showFullScreen()
        self.apply(profile)

    def apply(self, profile: SwitcherProfile) -> None:
        self.veil_shown_at = time.monotonic()
        self.applied_at = 0.0
        self.settle_seconds = max(DESKTOP_SETTLE_SECONDS, WALLPAPER_SETTLE_SECONDS if self.wallpaper_changes(profile) else 0.0)
        relaunches, skipping = self.relaunches, self.skipping
        self.applying = self.apply_worker.submit(
            lambda: self.actions.reopen_apps.around(relaunches, lambda: self.actions.apply_appearance.execute(profile.appearance, skipping))
        )
        self.preferences.set_current_profile(profile.entry.path)
        self.applying_path = str(profile.entry.path)
        self.apply_poll.start()

    def wallpaper_changes(self, profile: SwitcherProfile) -> bool:
        current = next((candidate for candidate in self.profiles if str(candidate.entry.path) == self.preferences.current_profile()), None)
        return current is None or current.appearance.wallpaper.desktop != profile.appearance.wallpaper.desktop

    def reveal_when_applied(self) -> None:
        """Brings the screen back once the profile is applied and the desktop has redrawn (and finished fading to a
        new wallpaper), so it opens straight onto the finished result."""
        if self.applying is None:
            return
        now = time.monotonic()
        if not self.applying.done():
            if now - self.veil_shown_at < APPLY_TIMEOUT_SECONDS:
                return
            logger.warning("Applying the profile is taking too long; showing the screen again")
        elif not self.applied_at:
            self.applied_at = now
            if self.applying.exception() is None:
                # While the screen is still dark: an open main window takes the new look unseen.
                self.events.announce(self.applying_path)
        if self.applying.done() and (now - self.veil_shown_at < MINIMUM_VEIL_SECONDS or now - self.applied_at < self.settle_seconds):
            return
        self.apply_poll.stop()
        if self.applying.done():
            try:
                for failure in self.applying.result().failures:
                    logger.warning("Profile switch: %s failed: %s", failure.label, failure.message)
            except Exception:
                logger.exception("Switching profile failed")
        self.update_tray()
        if self.fade.available:
            self.close_windows()
            self.when_done(self.fade_worker.submit(self.fade.up, VEIL_OUT_MILLISECONDS / 1000), self.close)
            return
        if not self.full_screen_layer:
            for window in self.windows:
                window.showNormal()
        self.animate(1.0, 0.0, VEIL_OUT_MILLISECONDS, lambda value: self.set_levels(BACKDROP_LEVEL * value, 0.0, value), self.close)

    def when_done(self, future: Future[None], then: FinishFunction) -> None:
        self.waits.append((future, then))
        self.wait_poll.start()

    def check_waits(self) -> None:
        finished = [wait for wait in self.waits if wait[0].done()]
        self.waits = [wait for wait in self.waits if not wait[0].done()]
        if not self.waits:
            self.wait_poll.stop()
        for future, then in finished:
            if future.exception() is not None:
                logger.error("Screen fade failed", exc_info=future.exception())
            then()

    def dismiss(self) -> None:
        if self.state != "picking":
            return
        self.state = "closing"
        self.keys.release()
        self.animate(1.0, 0.0, FADE_OUT_MILLISECONDS, lambda value: self.set_levels(BACKDROP_LEVEL * value, value, 0.0), self.close)

    def close(self) -> None:
        self.close_windows()
        self.state = "hidden"

    def close_windows(self) -> None:
        for window in self.windows:
            window.hide()
            window.deleteLater()
        self.windows = []
