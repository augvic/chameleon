import os

from PySide6.QtCore import ClassInfo, QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage

from ....configuration import Configuration

INTERFACE = "io.github.chameleon.Switcher"
ACTIVATION_TOKEN = "XDG_ACTIVATION_TOKEN"


# PySide6's stubs do not declare ClassInfo callable, though it is its documented use as a class decorator.
@ClassInfo({"D-Bus Interface": INTERFACE})  # type: ignore[call-arg]
class SwitcherService(QObject):  # type: ignore[operator]
    """The resident switcher's D-Bus face. The keyboard shortcut calls Next with gdbus, which answers in a few
    milliseconds, and D-Bus starts the switcher on demand the first time."""

    next_requested = Signal(str)
    cancel_requested = Signal()
    confirm_requested = Signal()

    def __init__(self, configuration: Configuration) -> None:
        super().__init__()
        self.bus_name = configuration.switcher_bus_name
        self.object_path = configuration.switcher_object_path

    def register(self) -> bool:
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected() or not bus.registerService(self.bus_name):
            return False
        return bus.registerObject(self.object_path, self, QDBusConnection.RegisterOption.ExportAllSlots)

    def ask_running_switcher(self) -> bool:
        message = QDBusMessage.createMethodCall(self.bus_name, self.object_path, INTERFACE, "Next")
        message.setArguments([os.environ.get(ACTIVATION_TOKEN, "")])
        reply = QDBusConnection.sessionBus().call(message)
        return reply.type() != QDBusMessage.MessageType.ErrorMessage

    @Slot(str)
    def Next(self, activation_token: str) -> None:  # noqa: N802 - D-Bus method names are capitalized by convention.
        """activation_token is the xdg-activation token the desktop gave the shortcut's command; it lets the
        switcher take keyboard focus, which Wayland compositors refuse to windows that just appear."""
        self.next_requested.emit(activation_token)

    @Slot()
    def Cancel(self) -> None:  # noqa: N802
        """Esc while the switcher shows: called by a temporary shortcut where the switcher gets no keyboard focus."""
        self.cancel_requested.emit()

    @Slot()
    def Confirm(self) -> None:  # noqa: N802
        """Enter while the switcher shows, the same way as Cancel."""
        self.confirm_requested.emit()
