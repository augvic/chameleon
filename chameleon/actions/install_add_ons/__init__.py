from ...catalog.add_ons import TILING_MY_GNOME, TILING_MY_GNOME_RELEASE
from ...environment import ExtensionInstaller, PackageInstaller
from ...models import AddOn, BackendResult


class InstallAddOns:
    """Installs the add-ons the user chose: every package at once, so the system asks for the password once, then
    each GNOME Shell extension, which GNOME confirms in its own dialog. Each add-on gets its own result."""

    def __init__(self, package_installer: PackageInstaller, extension_installer: ExtensionInstaller) -> None:
        self.package_installer = package_installer
        self.extension_installer = extension_installer

    def execute(self, add_ons: list[AddOn]) -> list[BackendResult]:
        results: list[BackendResult] = []
        packages = [add_on for add_on in add_ons if add_on.kind == "package"]
        if packages:
            outcome = self.package_installer.install([add_on.key for add_on in packages])
            message = "" if outcome.succeeded else self.failure(outcome.exit_code, outcome.stderr)
            results += [BackendResult(add_on.key, add_on.name, outcome.succeeded, message) for add_on in packages]
        for add_on in add_ons:
            if add_on.kind == "extension":
                error = self.extension_installer.install_remote(add_on.key)
            elif add_on.kind == "release" and add_on.key == TILING_MY_GNOME:
                error = self.extension_installer.install_release(add_on.key, TILING_MY_GNOME_RELEASE)
            else:
                continue
            results.append(BackendResult(add_on.key, add_on.name, not error, error))
        return results

    def failure(self, exit_code: int, stderr: str) -> str:
        # pkexec answers 126 when the password dialog is dismissed, 127 when not authorized.
        if exit_code in (126, 127):
            return "The administrator password was not given."
        lines = [line for line in stderr.strip().splitlines() if line.strip()]
        return lines[-1] if lines else f"The package manager stopped with code {exit_code}."
