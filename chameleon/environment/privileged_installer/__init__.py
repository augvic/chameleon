import shlex
from pathlib import Path

from ...errors import CommandFailedError
from ..command_runner import CommandRunner

AUTHENTICATION_TIMEOUT_SECONDS = 300.0
PKEXEC_DISMISSED = 126


class PrivilegedInstaller:
    """Copies files into system folders with one administrator prompt, shown by the system's own polkit agent.
    Chameleon never sees the password."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def install(self, files: list[tuple[Path, Path]]) -> None:
        if not self.command_runner.exists("pkexec"):
            raise CommandFailedError("Setting the login screen needs pkexec (polkit), which is not installed.")
        script = " && ".join(f"install -Dm644 {shlex.quote(str(source))} {shlex.quote(str(target))}" for source, target in files)
        result = self.command_runner.run(["pkexec", "/bin/sh", "-c", script], timeout=AUTHENTICATION_TIMEOUT_SECONDS)
        if result.exit_code == PKEXEC_DISMISSED:
            raise CommandFailedError("The login screen was not changed because the administrator prompt was cancelled.")
        if not result.succeeded:
            raise CommandFailedError(f"Could not update the login screen: {result.stderr.strip() or 'unknown error'}")
