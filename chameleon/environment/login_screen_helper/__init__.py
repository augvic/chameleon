import os
import pwd
import re
import shlex
from pathlib import Path

from ...errors import CommandFailedError, SafeError
from ..command_runner import CommandRunner

SCRIPT_PATH = Path(__file__).with_name("chameleon-login-screen.sh")
INSTALLED_PATH = "/usr/local/libexec/chameleon-login-screen"
RULE_PATH = "/etc/polkit-1/rules.d/50-chameleon-login-screen.rules"
VERSION_LINE = re.compile(r"^HELPER_VERSION=(\d+)$", re.MULTILINE)
USER_NAME = re.compile(r"^[a-z_][a-z0-9_.-]{0,31}\$?$")
AUTHENTICATION_TIMEOUT_SECONDS = 300.0
PKEXEC_DISMISSED = 126
PKEXEC_NOT_AUTHORIZED = 127


class LoginScreenHelper:
    """Runs chameleon-login-screen, the small root program that writes the login screen's settings.

    Without the user's standing permission it runs with the administrator password each time. With it, it is
    installed in a root-owned folder together with a polkit rule that lets this user, in an active local session,
    run that one program without a password; it checks everything it is given, so the permission cannot be bent
    into anything else."""

    def __init__(self, command_runner: CommandRunner, system_root: Path) -> None:
        self.command_runner = command_runner
        self.installed = system_root / INSTALLED_PATH.lstrip("/")
        self.rule = system_root / RULE_PATH.lstrip("/")

    def script(self) -> str:
        return SCRIPT_PATH.read_text(encoding="utf-8")

    def version(self, text: str) -> str:
        found = VERSION_LINE.search(text)
        return found.group(1) if found else ""

    def is_installed(self) -> bool:
        """Whether the installed helper is this Chameleon's version; an older one is reinstalled when allowed."""
        try:
            installed = self.installed.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return self.version(installed) == self.version(self.script())

    def apply(self, arguments: list[str], input_text: str, unattended: bool) -> None:
        """Runs `apply` with the arguments: through the installed helper when allowed to (no password), after
        installing it when allowed but missing (one password), or with the password otherwise."""
        command = ["apply", *arguments]
        if unattended and self.is_installed():
            self.run(["pkexec", str(self.installed), *command], input_text)
        elif unattended:
            self.run(["pkexec", "/bin/sh", "-c", f"{self.install_script()}\n{shlex.join([str(self.installed), *command])}"], input_text)
        else:
            self.run(["pkexec", "/bin/sh", "-c", self.script(), "chameleon-login-screen", *command], input_text)

    def authorize(self) -> None:
        self.run(["pkexec", "/bin/sh", "-c", self.install_script()], "")

    def revoke(self) -> None:
        if self.is_installed():
            self.run(["pkexec", str(self.installed), "uninstall"], "")
        elif self.installed.exists() or self.rule.exists():
            self.run(["pkexec", "/bin/sh", "-c", shlex.join(["rm", "-f", str(self.installed), str(self.rule)])], "")

    def install_script(self) -> str:
        """A shell script that installs the helper and the polkit rule. Their text travels inside the command
        itself, so nothing can swap a file between the password prompt and the install."""
        user = pwd.getpwuid(os.getuid()).pw_name
        if not USER_NAME.match(user):
            raise SafeError(f"The user name {user!r} cannot be used in a polkit rule.")
        helper = shlex.quote(str(self.installed))
        rule = shlex.quote(str(self.rule))
        return "\n".join(
            [
                "set -e",
                f"mkdir -p {shlex.quote(str(self.installed.parent))} {shlex.quote(str(self.rule.parent))}",
                f"cat >{helper}.new <<'CHAMELEON_HELPER_END'",
                self.script().rstrip("\n"),
                "CHAMELEON_HELPER_END",
                f"chmod 755 {helper}.new",
                f"mv -f {helper}.new {helper}",
                f"cat >{rule}.new <<'CHAMELEON_RULE_END'",
                self.rule_text(user),
                "CHAMELEON_RULE_END",
                f"chmod 644 {rule}.new",
                f"mv -f {rule}.new {rule}",
            ]
        )

    def rule_text(self, user: str) -> str:
        return "\n".join(
            [
                f"// Written by Chameleon: lets {user} update the login screen without a password, and nothing else.",
                "polkit.addRule(function (action, subject) {",
                '    if (action.id == "org.freedesktop.policykit.exec" &&',
                f'        action.lookup("program") == "{INSTALLED_PATH}" &&',
                f'        subject.user == "{user}" && subject.local && subject.active) {{',
                "        return polkit.Result.YES;",
                "    }",
                "});",
            ]
        )

    def run(self, arguments: list[str], input_text: str) -> None:
        if not self.command_runner.exists("pkexec"):
            raise CommandFailedError("Changing the login screen needs pkexec (polkit), which is not installed.")
        result = self.command_runner.run(arguments, timeout=AUTHENTICATION_TIMEOUT_SECONDS, input_text=input_text or None)
        if result.exit_code in (PKEXEC_DISMISSED, PKEXEC_NOT_AUTHORIZED):
            raise CommandFailedError("The login screen was not changed because the administrator password was not given.")
        if not result.succeeded:
            raise CommandFailedError(f"Could not update the login screen: {result.stderr.strip() or 'unknown error'}")
