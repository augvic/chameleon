import ast
import logging
import shlex
from concurrent.futures import ThreadPoolExecutor

from ....configuration import Configuration
from ....environment import CommandRunner
from ....models import Desktop

logger = logging.getLogger(__name__)
MEDIA_KEYS = "/org/gnome/settings-daemon/plugins/media-keys/"
LIST_KEY = f"{MEDIA_KEYS}custom-keybindings"
# Key name, D-Bus method, shortcut name.
KEYS = (
    ("Escape", "Cancel", "cancel"),
    ("Return", "Confirm", "confirm"),
    ("KP_Enter", "Confirm", "confirm-keypad"),
)


class SwitcherKeys:
    """Esc and Enter for the switcher on GNOME, which never gives the switcher keyboard focus (custom shortcuts get
    no activation token). While the switcher shows, these keys become temporary GNOME shortcuts that call the
    switcher over D-Bus; they are removed as soon as it closes, and again whenever the switcher starts or quits in
    case a crash left them behind. Elsewhere the switcher window gets the keys itself."""

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner) -> None:
        self.configuration = configuration
        self.command_runner = command_runner
        self.enabled = desktop.is_any("gnome") and command_runner.exists("dconf") and command_runner.exists("gdbus")
        # One worker keeps grab and release in order without holding up the switcher's animations.
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="switcher-keys")

    def grab(self) -> None:
        if self.enabled:
            self.worker.submit(self.write_bindings)

    def release(self) -> None:
        if self.enabled:
            self.worker.submit(self.remove_bindings)

    def release_now(self) -> None:
        """Waits for the removal, for when the switcher quits."""
        if self.enabled:
            self.release()
            self.worker.shutdown(wait=True)

    def paths(self) -> list[str]:
        return [f"{MEDIA_KEYS}custom-keybindings/chameleon-switcher-{name}/" for _key, _method, name in KEYS]

    def other_paths(self) -> list[str]:
        result = self.command_runner.run(["dconf", "read", LIST_KEY])
        try:
            value = ast.literal_eval(result.stdout.strip().removeprefix("@as ") or "[]") if result.succeeded else []
        except (ValueError, SyntaxError):
            return []
        ours = set(self.paths())
        return [path for path in value if isinstance(path, str) and path not in ours] if isinstance(value, list) else []

    def command(self, method: str) -> str:
        return shlex.join([
            "gdbus", "call", "--session", "--dest", self.configuration.switcher_bus_name,
            "--object-path", self.configuration.switcher_object_path, "--method", f"{self.configuration.switcher_bus_name}.{method}",
        ])

    def write_bindings(self) -> None:
        """One dconf transaction, so GNOME picks up all the keys at once."""
        paths = self.paths()
        document = "[/]\ncustom-keybindings=" + self.serialize_list([*self.other_paths(), *paths]) + "\n"
        for (key, method, name), path in zip(KEYS, paths, strict=True):
            document += (
                f"\n[{path.removeprefix(MEDIA_KEYS).rstrip('/')}]\n"
                f"binding={self.quote(key)}\ncommand={self.quote(self.command(method))}\nname={self.quote(f'Chameleon switcher ({name})')}\n"
            )
        if not self.command_runner.run(["dconf", "load", MEDIA_KEYS], input_text=document).succeeded:
            logger.warning("Could not add the switcher's temporary Esc and Enter shortcuts")

    def remove_bindings(self) -> None:
        others = self.other_paths()
        current = self.command_runner.run(["dconf", "read", LIST_KEY]).stdout.strip()
        if any(path in current for path in self.paths()):
            self.command_runner.run(["dconf", "write", LIST_KEY, self.serialize_list(others)])
        for path in self.paths():
            self.command_runner.run(["dconf", "reset", "-f", path])

    def serialize_list(self, paths: list[str]) -> str:
        return "[" + ", ".join(self.quote(path) for path in paths) + "]" if paths else "@as []"

    def quote(self, value: str) -> str:
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
