import logging
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Generic, TypeVar

from PySide6.QtCore import QEasingCurve, QTimer, QVariantAnimation
from PySide6.QtGui import QGuiApplication

from ...screen_fade import ScreenFade
from .screen_veil import ScreenVeil

logger = logging.getLogger(__name__)
FADE_IN_SECONDS = 0.32
FADE_OUT_SECONDS = 0.6
MINIMUM_DARK_SECONDS = 0.35
# Never leave the screen dark for long, even if applying hangs.
TIMEOUT_SECONDS = 12.0
POLL_MILLISECONDS = 16
Result = TypeVar("Result")


class ApplyTransition(Generic[Result]):
    """Runs an operation behind a dark screen, like the profile switcher does: the screen fades to black, the
    operation runs, and once the desktop has had time to redraw the screen fades back in onto the finished result. On
    GNOME the monitors' gamma is faded, which also darkens the top bar; elsewhere a black layer covers each monitor."""

    def __init__(self, fade: ScreenFade) -> None:
        self.fade = fade
        self.detected = False
        self.fade_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="apply-fade")
        self.work_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="apply-work")
        self.poll = QTimer()
        self.poll.setInterval(POLL_MILLISECONDS)
        self.poll.timeout.connect(self.step)
        self.veils: list[ScreenVeil] = []
        self.animation: QVariantAnimation | None = None
        self.state = "idle"
        self.waiting: Future[None] | None = None
        self.working: Future[Result] | None = None
        self.operation: Callable[[], Result] | None = None
        self.on_applied: Callable[[], None] | None = None
        self.on_finished: Callable[[Future[Result]], None] | None = None
        self.settle_seconds = 0.0
        self.dark_since = 0.0
        self.done_at = 0.0

    @property
    def busy(self) -> bool:
        return self.state != "idle"

    def run(
        self,
        operation: Callable[[], Result],
        settle_seconds: float,
        on_applied: Callable[[], None],
        on_finished: Callable[[Future[Result]], None],
    ) -> None:
        """on_applied runs while the screen is still dark; on_finished once it is back, with the operation's future."""
        if self.busy:
            return
        if not self.detected:
            self.detected = True
            self.fade.detect()
        self.operation, self.settle_seconds = operation, settle_seconds
        self.on_applied, self.on_finished = on_applied, on_finished
        self.state = "darkening"
        if self.fade.available:
            self.waiting = self.fade_worker.submit(self.fade.down, FADE_IN_SECONDS)
            self.poll.start()
            return
        self.show_veils()
        self.animate(0.0, 1.0, FADE_IN_SECONDS, self.start_work)

    def step(self) -> None:
        if self.state == "darkening" and self.waiting is not None and self.waiting.done():
            self.report_fade_error(self.waiting)
            self.start_work()
        elif self.state == "working":
            self.check_work()
        elif self.state == "revealing" and self.waiting is not None and self.waiting.done():
            self.report_fade_error(self.waiting)
            self.finish()

    def start_work(self) -> None:
        self.state = "working"
        self.dark_since = time.monotonic()
        self.done_at = 0.0
        assert self.operation is not None
        self.working = self.work_worker.submit(self.operation)
        self.poll.start()

    def check_work(self) -> None:
        if self.working is None:
            return
        now = time.monotonic()
        if not self.working.done():
            if now - self.dark_since < TIMEOUT_SECONDS:
                return
            logger.warning("Applying is taking too long; showing the screen again")
        elif not self.done_at:
            self.done_at = now
        if self.working.done() and (now - self.dark_since < MINIMUM_DARK_SECONDS or now - self.done_at < self.settle_seconds):
            return
        self.reveal()

    def reveal(self) -> None:
        self.state = "revealing"
        if self.on_applied is not None and self.working is not None and self.working.done() and self.working.exception() is None:
            try:
                self.on_applied()
            except Exception:
                logger.exception("Updating Chameleon after applying failed")
        if self.fade.available:
            self.waiting = self.fade_worker.submit(self.fade.up, FADE_OUT_SECONDS)
            return
        self.poll.stop()
        self.animate(1.0, 0.0, FADE_OUT_SECONDS, self.finish)

    def finish(self) -> None:
        self.poll.stop()
        self.close_veils()
        self.state = "idle"
        if self.working is not None and self.on_finished is not None:
            self.on_finished(self.working)

    def restore_screen(self) -> None:
        """For when Chameleon quits mid-transition: the screen must never stay dark."""
        if self.busy and self.fade.available:
            self.fade.restore()

    def report_fade_error(self, future: Future[None]) -> None:
        if future.exception() is not None:
            logger.error("Screen fade failed", exc_info=future.exception())

    def show_veils(self) -> None:
        self.veils = [ScreenVeil(screen) for screen in QGuiApplication.screens()]
        for veil in self.veils:
            veil.show()

    def close_veils(self) -> None:
        for veil in self.veils:
            veil.hide()
            veil.deleteLater()
        self.veils = []

    def set_level(self, level: float) -> None:
        for veil in self.veils:
            veil.set_level(level)

    def animate(self, start: float, end: float, seconds: float, finished: Callable[[], None]) -> None:
        animation = QVariantAnimation()
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setDuration(round(seconds * 1000))
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(lambda value: self.set_level(float(value)))
        animation.finished.connect(finished)
        self.animation = animation
        animation.start()
