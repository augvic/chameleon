import os
import time
from concurrent.futures import Future

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from chameleon.ui.main_window.apply_transition import ApplyTransition  # noqa: E402

application = QApplication.instance() or QApplication([])


class FakeFade:
    def __init__(self, available: bool) -> None:
        self.available = available
        self.events: list[str] = []

    def detect(self) -> bool:
        return self.available

    def down(self, seconds: float) -> None:
        self.events.append("down")

    def up(self, seconds: float) -> None:
        self.events.append("up")

    def restore(self) -> None:
        self.events.append("restore")


def run_until_idle(transition: ApplyTransition[str]) -> None:
    deadline = time.monotonic() + 5
    while transition.busy and time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.005)
    assert not transition.busy


def test_gamma_fade_wraps_the_operation() -> None:
    fade = FakeFade(available=True)
    transition: ApplyTransition[str] = ApplyTransition(fade)  # type: ignore[arg-type]
    finished: list[Future[str]] = []

    def operation() -> str:
        fade.events.append("apply")
        return "done"

    transition.run(operation, 0.0, lambda: fade.events.append("restyle"), finished.append)
    run_until_idle(transition)
    assert fade.events == ["down", "apply", "restyle", "up"]
    assert finished[0].result() == "done"


def test_veil_is_used_without_gamma_and_errors_reach_the_caller() -> None:
    fade = FakeFade(available=False)
    transition: ApplyTransition[str] = ApplyTransition(fade)  # type: ignore[arg-type]
    finished: list[Future[str]] = []
    restyled: list[bool] = []

    def failing() -> str:
        raise RuntimeError("boom")

    transition.run(failing, 0.0, lambda: restyled.append(True), finished.append)
    run_until_idle(transition)
    assert fade.events == []
    assert restyled == []
    assert isinstance(finished[0].exception(), RuntimeError)
    assert transition.veils == []
