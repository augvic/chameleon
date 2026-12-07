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

    def install(
        self,
        files: list[tuple[Path, Path]],
        owners: dict[Path, tuple[str, Path]] | None = None,
        folders: list[tuple[Path, Path]] | None = None,
        commands: list[list[str]] | None = None,
    ) -> None:
        """Installs files (source, target) and folders (source, target), then runs commands, all as root.

        A target listed in owners lives in a service user's home: it and the folders created for it, from that home
        down, are handed to that user, so the service can still write its own files next to them."""
        if not self.command_runner.exists("pkexec"):
            raise CommandFailedError("Setting the login screen needs pkexec (polkit), which is not installed.")
        steps = [self.install_file(source, target, (owners or {}).get(target)) for source, target in files]
        steps += [self.install_folder(source, target) for source, target in folders or []]
        steps += [shlex.join(command) for command in commands or []]
        if not steps:
            return
        result = self.command_runner.run(["pkexec", "/bin/sh", "-c", " && ".join(steps)], timeout=AUTHENTICATION_TIMEOUT_SECONDS)
        if result.exit_code == PKEXEC_DISMISSED:
            raise CommandFailedError("The login screen was not changed because the administrator prompt was cancelled.")
        if not result.succeeded:
            raise CommandFailedError(f"Could not update the login screen: {result.stderr.strip() or 'unknown error'}")

    def install_file(self, source: Path, target: Path, owner: tuple[str, Path] | None) -> str:
        step = f"install -Dm644 {shlex.quote(str(source))} {shlex.quote(str(target))}"
        if owner is None:
            return step
        user, home = owner
        handed = [target, *(folder for folder in target.parents if folder.is_relative_to(home) and folder != home)]
        return f"{step} && chown {shlex.quote(user + ':')} {' '.join(shlex.quote(str(path)) for path in handed)}"

    def install_folder(self, source: Path, target: Path) -> str:
        quoted = shlex.quote(str(target))
        return f"mkdir -p {quoted} && cp -a --no-preserve=ownership {shlex.quote(str(source))}/. {quoted}/ && chmod -R a+rX {quoted}"
