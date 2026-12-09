import re
from pathlib import Path

from ....environment import CommandRunner, IniEditor

DBUS = ["--session", "--dest", "org.freedesktop.DBus", "--object-path", "/org/freedesktop/DBus"]
SERVICE = re.compile(r"org\.kde\.dolphin-(\d+)")
WINDOW = "/dolphin/Dolphin_1"
# Waits in the background for the old Dolphin processes to end, then starts Dolphin: the processes are named in
# its arguments, after the folder that lists running processes. It gives up after a minute (5 checks a second),
# when Dolphin stayed open, for instance because it asked something before quitting.
REOPEN_SCRIPT = """processes="$1"
shift
checks=0
while [ "$checks" -lt 300 ]; do
    running=no
    for pid in "$@"; do
        [ ! -e "$processes/$pid" ] || running=yes
    done
    [ "$running" = yes ] || exec dolphin
    sleep 0.2
    checks=$((checks + 1))
done
"""


class OpenDolphin:
    """Reopens Dolphin windows that are open while the icon theme changes. Dolphin redraws its files in the new icons,
    but keeps the old ones in its Places panel and in items it does not redraw, until a window opens anew. Dolphin
    saves its windows and tabs when it quits and restores them when it starts with no folder named, so closing it
    and starting it again brings everything back in the new icons. It is left alone when the user turned that off.

    Dolphin can take several seconds to quit while it saves its session and ends its helpers, so the new one is
    started by a small waiter in the background: the change is applied without waiting, and Dolphin always comes
    back once the old one is gone."""

    def __init__(self, command_runner: CommandRunner, ini_editor: IniEditor, dolphinrc: Path, processes: Path = Path("/proc")) -> None:
        self.command_runner = command_runner
        self.ini_editor = ini_editor
        self.dolphinrc = dolphinrc
        self.processes = processes

    def reopen(self) -> bool:
        if not self.remembers_tabs():
            return False
        services = [service for service in self.services() if self.has_window(service)]
        if not services:
            return False
        for service in services:
            self.command_runner.run(["gdbus", "call", "--session", "--dest", service, "--object-path", WINDOW, "--method", "org.kde.dolphin.MainWindow.quit"], timeout=5)
        pids = [match.group(1) for match in (SERVICE.fullmatch(service) for service in services) if match is not None]
        self.command_runner.spawn(["sh", "-c", REOPEN_SCRIPT, "chameleon-reopen-dolphin", str(self.processes), *pids])
        return True

    def remembers_tabs(self) -> bool:
        value = self.ini_editor.read(self.dolphinrc).get("General", {}).get("RememberOpenedTabs", "true")
        return value.strip().lower() not in ("false", "0", "no", "off")

    def services(self) -> list[str]:
        result = self.command_runner.run(["gdbus", "call", *DBUS, "--method", "org.freedesktop.DBus.ListNames"], timeout=5)
        return sorted({match.group(0) for match in SERVICE.finditer(result.stdout)}) if result.succeeded else []

    def has_window(self, service: str) -> bool:
        """Dolphin started only to answer D-Bus (for file dialogs or "show in folder") has no window to reopen."""
        result = self.command_runner.run(["gdbus", "introspect", "--session", "--dest", service, "--object-path", WINDOW], timeout=5)
        return result.succeeded and "org.kde.dolphin.MainWindow" in result.stdout
