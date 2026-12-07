import os
import shutil
import subprocess
import sys

from ...models import CommandResult

BUNDLE_LIBRARY_VARIABLES = ("LD_LIBRARY_PATH", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "PYTHONHOME", "PYTHONPATH")


class SubprocessCommandRunner:
    timeout_seconds: float = 60.0

    def exists(self, program: str) -> bool:
        return shutil.which(program, path=self.host_environment().get("PATH")) is not None

    def run(
        self, arguments: list[str], extra_environment: dict[str, str] | None = None, timeout: float | None = None, input_text: str | None = None
    ) -> CommandResult:
        if not self.exists(arguments[0]) and not os.path.isabs(arguments[0]):
            return CommandResult(127, "", f"{arguments[0]}: command not found")
        completed = subprocess.run(
            arguments,
            capture_output=True,
            input=input_text,
            text=True,
            timeout=timeout or self.timeout_seconds,
            env=self.merged_environment(extra_environment),
            check=False,
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)

    def spawn(self, arguments: list[str], extra_environment: dict[str, str] | None = None) -> None:
        subprocess.Popen(
            arguments,
            env=self.merged_environment(extra_environment),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def merged_environment(self, extra_environment: dict[str, str] | None) -> dict[str, str]:
        environment = self.host_environment()
        environment.update(extra_environment or {})
        return environment

    def host_environment(self) -> dict[str, str]:
        """Child processes must see the host's libraries, not the ones bundled inside a frozen build or AppImage."""
        environment = dict(os.environ)
        if not (getattr(sys, "frozen", False) or "APPIMAGE" in environment):
            return environment
        for variable in BUNDLE_LIBRARY_VARIABLES:
            original = environment.pop(f"{variable}_ORIG", None)
            if original:
                environment[variable] = original
            else:
                environment.pop(variable, None)
        return environment
