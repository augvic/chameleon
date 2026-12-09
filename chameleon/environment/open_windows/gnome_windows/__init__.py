import ast
import json
import re
import shutil
from pathlib import Path

from ....models import AppRelaunch, OpenWindow
from ...command_runner import CommandRunner
from ...gsettings import GSettings

UUID = "chameleon@augvic"
# The id the extension had before; its copy is replaced by this one.
OLD_UUIDS = ("chameleon-windows@augvic",)
EXTENSION_FILES = Path(__file__).with_name("extension")
OBJECT_PATH = "/io/github/chameleon/Windows"
INTERFACE = "io.github.chameleon.Windows"
SHELL = "org.gnome.shell"


class GnomeWindows:
    """GNOME through Chameleon's own small GNOME Shell extension, the only way to see and place windows on GNOME's
    Wayland session. Chameleon installs it itself; GNOME Shell only loads a newly installed extension at the next
    login, so until then this reports itself unavailable."""

    def __init__(self, command_runner: CommandRunner, gsettings: GSettings, data_home: Path) -> None:
        self.command_runner = command_runner
        self.gsettings = gsettings
        self.extensions = data_home / "gnome-shell" / "extensions"
        self.folder = self.extensions / UUID

    def is_available(self) -> bool:
        result = self.command_runner.run(["gdbus", "introspect", "--session", "--dest", "org.gnome.Shell", "--object-path", OBJECT_PATH], timeout=5)
        return result.succeeded and INTERFACE in result.stdout

    def windows(self) -> list[OpenWindow]:
        result = self.call("List")
        match = re.match(r"^\('(.*)',\)$", result.strip(), re.DOTALL)
        if match is None:
            return []
        try:
            raw = json.loads(match.group(1).replace("\\'", "'"))
        except json.JSONDecodeError:
            return []
        return [self.window(item) for item in raw if isinstance(item, dict) and item.get("app")]

    def window(self, item: dict[str, object]) -> OpenWindow:
        def number(key: str) -> int:
            value = item.get(key, 0)
            return int(value) if isinstance(value, (int, float)) else 0

        return OpenWindow(
            app=str(item["app"]), pid=number("pid"), x=number("x"), y=number("y"), width=number("width"), height=number("height"),
            workspace=str(number("workspace")), maximized=bool(item.get("maximized")), fullscreen=bool(item.get("fullscreen")),
            minimized=bool(item.get("minimized")),
        )

    def close(self, apps: list[str]) -> None:
        self.call("Close", json.dumps(apps))

    def reopen(self, relaunches: list[AppRelaunch]) -> None:
        plan = [
            {"app": window.app, "x": window.x, "y": window.y, "width": window.width, "height": window.height,
             "workspace": int(window.workspace) if window.workspace.lstrip("-").isdigit() else -1,
             "maximized": window.maximized, "fullscreen": window.fullscreen, "minimized": window.minimized}
            for relaunch in relaunches for window in relaunch.windows
        ]
        self.call("Place", json.dumps(plan))
        for relaunch in relaunches:
            # The entry's own command, as a menu runs it with no file; gio launch only for entries without one.
            self.command_runner.spawn(list(relaunch.command) if relaunch.command else ["gio", "launch", str(relaunch.desktop_file)])

    def call(self, method: str, *arguments: str) -> str:
        result = self.command_runner.run(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", OBJECT_PATH, "--method", f"{INTERFACE}.{method}", *arguments], timeout=5
        )
        return result.stdout if result.succeeded else ""

    def install(self) -> bool:
        """Puts the extension in place for the running GNOME Shell version and enables it. True when something changed."""
        version = re.search(r"GNOME Shell (\d+)", self.command_runner.run(["gnome-shell", "--version"], timeout=5).stdout)
        if version is None:
            return False
        files = {
            "extension.js": (EXTENSION_FILES / "extension.js").read_text(encoding="utf-8"),
            "metadata.json": (EXTENSION_FILES / "metadata.json.in").read_text(encoding="utf-8").replace("@SHELL_VERSION@", version.group(1)),
        }
        changed = False
        for name, text in files.items():
            target = self.folder / name
            if not target.is_file() or target.read_text(encoding="utf-8", errors="replace") != text:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                changed = True
        retired = self.retire_old()
        enabled = self.enable()
        return changed or retired or enabled

    def retire_old(self) -> bool:
        """Removes the extension under its old id. Its folder goes at once: GNOME Shell keeps running what it loaded
        until logout, and from the next login loads only this one. The old id leaves the enabled list only once this
        one runs, since GNOME Shell turns an extension off the moment it leaves that list."""
        changed = False
        for old in OLD_UUIDS:
            folder = self.extensions / old
            if folder.is_dir():
                shutil.rmtree(folder, ignore_errors=True)
                changed = True
        enabled = self.extension_list("enabled-extensions")
        stale = [old for old in OLD_UUIDS if enabled is not None and old in enabled]
        if enabled is not None and stale and self.is_running():
            self.gsettings.set_raw(SHELL, "enabled-extensions", self.render([uuid for uuid in enabled if uuid not in stale]))
            changed = True
        return changed

    def is_running(self) -> bool:
        """Whether GNOME Shell runs this extension now (state 1, active)."""
        result = self.command_runner.run(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Shell.Extensions", "--object-path", "/org/gnome/Shell/Extensions",
             "--method", "org.gnome.Shell.Extensions.GetExtensionInfo", UUID], timeout=5
        )
        state = re.search(r"'state': <(\d+)", result.stdout) if result.succeeded else None
        return state is not None and state.group(1) == "1"

    def enable(self) -> bool:
        enabled = self.extension_list("enabled-extensions")
        changed = False
        if enabled is not None and UUID not in enabled:
            self.gsettings.set_raw(SHELL, "enabled-extensions", self.render([*enabled, UUID]))
            changed = True
        disabled = self.extension_list("disabled-extensions")
        if disabled is not None and UUID in disabled:
            self.gsettings.set_raw(SHELL, "disabled-extensions", self.render([uuid for uuid in disabled if uuid != UUID]))
            changed = True
        return changed

    def extension_list(self, key: str) -> list[str] | None:
        raw = (self.gsettings.get(SHELL, key) or "").removeprefix("@as").strip()
        try:
            value = ast.literal_eval(raw) if raw else None
        except (ValueError, SyntaxError):
            return None
        return [item for item in value if isinstance(item, str)] if isinstance(value, list) else None

    def render(self, items: list[str]) -> str:
        return "[" + ", ".join(self.gsettings.serialize_string(item) for item in items) + "]"
