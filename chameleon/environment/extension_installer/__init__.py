import ast
import re
import urllib.request
from pathlib import Path

from ..command_runner import CommandRunner
from ..gsettings import GSettings

SHELL_EXTENSIONS = ["--session", "--dest", "org.gnome.Shell.Extensions", "--object-path", "/org/gnome/Shell/Extensions"]
# GNOME Shell waits for the user to answer its own install dialog.
ANSWER_TIMEOUT_SECONDS = 600.0
DOWNLOAD_TIMEOUT_SECONDS = 60
SHELL = "org.gnome.shell"


class ExtensionInstaller:
    """Installs GNOME Shell extensions. Those on extensions.gnome.org go through GNOME Shell itself, which asks the
    user in its own dialog and fetches the version made for the running Shell. Those released on GitHub are
    downloaded as the release's packed zip and installed with gnome-extensions, then enabled; GNOME Shell loads
    them at the next login."""

    def __init__(self, command_runner: CommandRunner, gsettings: GSettings, downloads: Path) -> None:
        self.command_runner = command_runner
        self.gsettings = gsettings
        self.downloads = downloads

    def install_remote(self, uuid: str) -> str:
        """"" when installed, else why not."""
        result = self.command_runner.run(
            ["gdbus", "call", *SHELL_EXTENSIONS, "--method", "org.gnome.Shell.Extensions.InstallRemoteExtension", uuid], timeout=ANSWER_TIMEOUT_SECONDS
        )
        if not result.succeeded:
            return result.stderr.strip() or "GNOME Shell did not install it."
        answer = re.search(r"'(\w+)'", result.stdout)
        if answer is not None and answer.group(1) == "successful":
            return ""
        return "Cancelled." if answer is not None and answer.group(1) == "cancelled" else f"GNOME Shell answered {result.stdout.strip()}."

    def install_release(self, uuid: str, url: str) -> str:
        """"" when installed, else why not."""
        archive = self.downloads / f"{uuid}.shell-extension.zip"
        error = self.download(url, archive)
        if error:
            return error
        result = self.command_runner.run(["gnome-extensions", "install", "--force", str(archive)], timeout=60)
        archive.unlink(missing_ok=True)
        if not result.succeeded:
            return result.stderr.strip() or "gnome-extensions could not install it."
        self.enable(uuid)
        return ""

    def download(self, url: str, target: Path) -> str:
        target.parent.mkdir(parents=True, exist_ok=True)
        if self.command_runner.exists("curl"):
            result = self.command_runner.run(["curl", "--fail", "--location", "--silent", "--show-error", "--output", str(target), url], timeout=DOWNLOAD_TIMEOUT_SECONDS)
            return "" if result.succeeded else f"Could not download it: {result.stderr.strip() or 'no release found'}."
        try:
            with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:  # noqa: S310 - a fixed https URL.
                target.write_bytes(response.read())
        except OSError as error:
            return f"Could not download it: {error}."
        return ""

    def enable(self, uuid: str) -> None:
        """Listed as enabled, GNOME Shell turns it on as soon as it loads it."""
        if self.command_runner.run(["gnome-extensions", "enable", uuid], timeout=10).succeeded:
            return
        raw = (self.gsettings.get(SHELL, "enabled-extensions") or "").removeprefix("@as").strip()
        try:
            enabled = ast.literal_eval(raw) if raw else []
        except (ValueError, SyntaxError):
            return
        if isinstance(enabled, list) and uuid not in enabled:
            items = [*(item for item in enabled if isinstance(item, str)), uuid]
            self.gsettings.set_raw(SHELL, "enabled-extensions", "[" + ", ".join(self.gsettings.serialize_string(item) for item in items) + "]")
