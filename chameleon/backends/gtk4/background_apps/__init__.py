import re
from pathlib import Path

from ....environment import CommandRunner

DBUS = ["--session", "--dest", "org.freedesktop.DBus", "--object-path", "/org/freedesktop/DBus"]
APPLICATION_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+)+$")
# Parts of the desktop itself, never apps to restart.
DESKTOP_SERVICES = ("org.freedesktop.", "org.kde.", "org.gnome.Shell", "org.gnome.Mutter.", "org.gnome.SettingsDaemon.", "org.gnome.SessionManager", "org.a11y.", "ca.desrt.")
# Waits in the background until the app shows no window, then asks it to quit (and to end, if "quit" leaves it
# running in the background); the first check is immediate. Windows
# are counted on the accessibility bus, which lists only the windows an app really shows: some apps keep a hidden
# window while they run in the background. An app missing there is judged by the windows it exports on D-Bus
# instead, so an app with a window open is never taken for one without. Gives up after three hours (a check every
# half second, so a closed app is ready to reopen in the new colors almost at once) or as soon as the app is gone.
QUIT_WHEN_CLOSED_SCRIPT = """service="$1"
path="$2"
pid="$3"
grace="${4:-1}"
accessibility="$(gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.a11y.Bus.GetAddress 2>/dev/null | sed -n "s/^('\\(.*\\)',)$/\\1/p")"

shown_windows() {
    [ -n "$accessibility" ] || return 1
    applications="$(gdbus call --address "$accessibility" --dest org.a11y.atspi.Registry --object-path /org/a11y/atspi/accessible/root --method org.a11y.atspi.Accessible.GetChildren 2>/dev/null)" || return 1
    for bus in $(printf '%s' "$applications" | grep -o "':[0-9.]*'" | tr -d "'"); do
        owner="$(gdbus call --address "$accessibility" --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.GetConnectionUnixProcessID "$bus" 2>/dev/null | sed -n 's/^(uint32 \\([0-9]*\\),)$/\\1/p')"
        if [ "$owner" = "$pid" ]; then
            gdbus call --address "$accessibility" --dest "$bus" --object-path /org/a11y/atspi/accessible/root --method org.a11y.atspi.Accessible.GetChildren 2>/dev/null | grep -o "':[0-9.]*', [a-z ]*'" | wc -l
            return 0
        fi
    done
    return 1
}

exported_windows() {
    gdbus introspect --session --dest "$service" --object-path "$path/window" 2>/dev/null | grep -c 'node [0-9]'
}

checks=0
while [ "$checks" -lt 21600 ]; do
    # The process watched is gone (Chameleon may have ended it and started a new one under the same name): done.
    [ -e "/proc/$pid" ] || exit 0
    gdbus introspect --session --dest "$service" --object-path "$path" >/dev/null 2>&1 || exit 0
    windows="$(shown_windows)" || windows="$(exported_windows)"
    if [ "${windows:-0}" -eq 0 ]; then
        gdbus call --session --dest "$service" --object-path "$path" --method org.gtk.Actions.Activate quit "[]" "{}" >/dev/null 2>&1
        # Reopening the app while the old process lives brings back the old colors, so it must be gone at once.
        # Some apps take seconds to quit, and background services (Software) close their windows but keep running:
        # still alive after the grace period (a second) and still showing nothing, the process is asked to end.
        waited=0
        while [ -e "/proc/$pid" ] && [ "$waited" -lt "$((grace * 10))" ]; do
            sleep 0.1
            waited=$((waited + 1))
        done
        if [ -e "/proc/$pid" ]; then
            windows="$(shown_windows)" || windows="$(exported_windows)"
            [ "${windows:-1}" -ne 0 ] || kill -TERM "$pid" 2>/dev/null
        fi
        exit 0
    fi
    sleep 0.5
    checks=$((checks + 1))
done
"""


class BackgroundApps:
    """Ends libadwaita apps that keep running in the background, so they start again in the new color scheme.

    libadwaita apps read the scheme once, when their process starts. Some (Files, Software and others) keep running
    after their last window closes, so opening them again shows the old colors until the next login. Apps with no
    window are asked to quit right away; apps with windows are left as they are, and asked to quit once their last
    window closes, so nothing open is ever taken away. Only apps that offer a "quit" action are touched. A small
    waiter in the background does the watching, so applying never waits for it."""

    def __init__(self, command_runner: CommandRunner, processes: Path = Path("/proc")) -> None:
        self.command_runner = command_runner
        self.processes = processes

    def restart_when_closed(self) -> list[str]:
        touched: list[str] = []
        for service in self.application_names():
            path = "/" + service.replace(".", "/").replace("-", "_")
            pid = self.libadwaita_pid(service, path)
            if pid is None or not self.can_quit(service, path):
                continue
            self.command_runner.spawn(["sh", "-c", QUIT_WHEN_CLOSED_SCRIPT, "chameleon-quit-when-closed", service, path, pid])
            touched.append(service)
        return touched

    def application_names(self) -> list[str]:
        result = self.command_runner.run(["gdbus", "call", *DBUS, "--method", "org.freedesktop.DBus.ListNames"], timeout=5)
        if not result.succeeded:
            return []
        names = re.findall(r"'([^']*)'", result.stdout)
        return sorted(name for name in names if APPLICATION_NAME.match(name) and not name.startswith(DESKTOP_SERVICES))

    def libadwaita_pid(self, service: str, path: str) -> str | None:
        """The process of a GTK application built on libadwaita, or None for anything else."""
        introspection = self.command_runner.run(["gdbus", "introspect", "--session", "--dest", service, "--object-path", path], timeout=5)
        if not introspection.succeeded or "org.gtk.Application" not in introspection.stdout:
            return None
        owner = self.command_runner.run(["gdbus", "call", *DBUS, "--method", "org.freedesktop.DBus.GetConnectionUnixProcessID", service], timeout=5)
        pid = re.search(r"uint32 (\d+)", owner.stdout) if owner.succeeded else None
        if pid is None:
            return None
        try:
            maps = (self.processes / pid.group(1) / "maps").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        return pid.group(1) if "libadwaita-1" in maps else None

    def can_quit(self, service: str, path: str) -> bool:
        actions = self.command_runner.run(["gdbus", "call", "--session", "--dest", service, "--object-path", path, "--method", "org.gtk.Actions.List"], timeout=5)
        return actions.succeeded and "'quit'" in actions.stdout
