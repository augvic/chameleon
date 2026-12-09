from pathlib import Path

from ...models import CommandResult
from ..command_runner import CommandRunner

# Each family's package manager, run as administrator, installing without questions of its own.
MANAGERS: dict[str, list[str]] = {
    "arch": ["pacman", "-S", "--needed", "--noconfirm"],
    "debian": ["apt-get", "install", "-y"],
    "fedora": ["dnf", "install", "-y"],
    "suse": ["zypper", "--non-interactive", "install"],
}
# The package that provides each add-on, per family; a family missing from an entry has none in its repositories.
PACKAGES: dict[str, dict[str, str]] = {
    "kvantum": {"arch": "kvantum", "debian": "qt-style-kvantum", "fedora": "kvantum", "suse": "kvantum-qt6"},
    "adw-gtk3": {"arch": "adw-gtk-theme", "fedora": "adw-gtk3-theme"},
    "qt6ct": {"arch": "qt6ct", "debian": "qt6ct", "fedora": "qt6ct", "suse": "qt6ct"},
    "breeze": {"arch": "breeze", "debian": "kde-style-breeze", "fedora": "plasma-breeze", "suse": "breeze6-style"},
}
INSTALL_TIMEOUT_SECONDS = 1800.0


class PackageInstaller:
    """Installs add-on packages with the distribution's own package manager, through pkexec, so the system asks
    for the administrator password once for all of them. The family comes from /etc/os-release (ID, then
    ID_LIKE), so derivatives (Manjaro, Ubuntu, Mint, Nobara, …) are recognized too."""

    def __init__(self, command_runner: CommandRunner, system_root: Path) -> None:
        self.command_runner = command_runner
        self.os_release = system_root / "etc" / "os-release"

    def family(self) -> str:
        try:
            text = self.os_release.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        names = [fields.get("ID", "").strip('"'), *fields.get("ID_LIKE", "").strip('"').split()]
        aliases = {"ubuntu": "debian", "opensuse": "suse", "opensuse-tumbleweed": "suse", "opensuse-leap": "suse", "rhel": "fedora", "centos": "fedora"}
        for name in names:
            family = aliases.get(name, name)
            if family in MANAGERS:
                return family
        return ""

    def package(self, key: str) -> str:
        return PACKAGES.get(key, {}).get(self.family(), "")

    def can_install(self, key: str) -> bool:
        family = self.family()
        return bool(self.package(key)) and self.command_runner.exists("pkexec") and self.command_runner.exists(MANAGERS[family][0])

    def install(self, keys: list[str]) -> CommandResult:
        packages = [package for key in keys if (package := self.package(key))]
        return self.command_runner.run(["pkexec", *MANAGERS[self.family()], *packages], timeout=INSTALL_TIMEOUT_SECONDS)
