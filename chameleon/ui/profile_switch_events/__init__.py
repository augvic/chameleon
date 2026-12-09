from PySide6.QtCore import SLOT, QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage

from ...configuration import Configuration

INTERFACE = "io.github.chameleon.Switcher"
APPLIED = "ProfileApplied"


class ProfileSwitchEvents(QObject):
    """Tells other Chameleon windows that the quick switcher applied a profile. The switcher runs in a process of its
    own, so it says so on the session bus (a signal carrying the profile's path), and an open main window takes the
    new look too, as it does after its own Apply."""

    applied = Signal(str)

    def __init__(self, configuration: Configuration) -> None:
        super().__init__()
        self.object_path = configuration.switcher_object_path

    def announce(self, profile_path: str) -> None:
        message = QDBusMessage.createSignal(self.object_path, INTERFACE, APPLIED)
        message.setArguments([profile_path])
        QDBusConnection.sessionBus().send(message)

    def watch(self) -> bool:
        # PySide6 wants the slot as text at run time, though its stubs declare bytes.
        slot = SLOT("on_applied(QString)")
        return bool(QDBusConnection.sessionBus().connect("", self.object_path, INTERFACE, APPLIED, self, slot))  # type: ignore[call-overload]

    @Slot(str)
    def on_applied(self, profile_path: str) -> None:
        self.applied.emit(profile_path)
