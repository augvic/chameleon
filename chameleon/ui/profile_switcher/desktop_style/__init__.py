import re

from PySide6.QtCore import SLOT, QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection

from ....environment import CommandRunner

PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SETTINGS = "org.freedesktop.portal.Settings"
PREFERS_LIGHT = 2


class DesktopStyle(QObject):
    """Whether the desktop's panels are dark right now, as the settings portal tells every app, and when that
    changes. It follows the system itself, so a look applied from the main window counts as much as a profile switch.
    The portal's "no preference" keeps GNOME's panel dark; only an explicit light preference makes it light."""

    changed = Signal()

    def __init__(self, command_runner: CommandRunner) -> None:
        super().__init__()
        self.command_runner = command_runner

    def watch(self) -> bool:
        # PySide6 wants the slot as text at run time, though its stubs declare bytes.
        slot = SLOT("on_setting_changed()")
        return bool(QDBusConnection.sessionBus().connect("", PORTAL_PATH, SETTINGS, "SettingChanged", self, slot))  # type: ignore[call-overload]

    @Slot()
    def on_setting_changed(self) -> None:
        self.changed.emit()

    def panel_dark(self) -> bool | None:
        """None when no portal answers; the caller then falls back on what it knows."""
        result = self.command_runner.run(
            ["gdbus", "call", "--session", "--dest", PORTAL, "--object-path", PORTAL_PATH, "--method", f"{SETTINGS}.ReadOne", "org.freedesktop.appearance", "color-scheme"],
            timeout=2,
        )
        match = re.search(r"uint32 (\d+)", result.stdout) if result.succeeded else None
        return None if match is None else int(match.group(1)) != PREFERS_LIGHT
