from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner
from ...environment.open_windows import GnomeWindows
from ...models import Desktop
from ..register_switch_shortcut import RegisterSwitchShortcut

ICON_SIZE = "256x256"
# Characters the desktop entry format needs escaped inside a quoted Exec argument.
EXEC_RESERVED = ('"', "`", "$", "\\")


class IntegrateDesktop:
    """Keeps the desktop pointing at the AppImage that is running: the application menu entry and its icon (read by
    GNOME, KDE Plasma, Xfce, Cinnamon and launchers such as rofi or fuzzel alike), and the profile switcher's
    shortcut, autostart and D-Bus activation. Moving or updating the AppImage then needs nothing by hand."""

    def __init__(
        self, configuration: Configuration, command_runner: CommandRunner, register_switch_shortcut: RegisterSwitchShortcut, desktop: Desktop, gnome_windows: GnomeWindows
    ) -> None:
        self.desktop = desktop
        self.gnome_windows = gnome_windows
        self.configuration = configuration
        self.command_runner = command_runner
        self.register_switch_shortcut = register_switch_shortcut
        self.applications = configuration.data_home / "applications"
        self.menu_entry = self.applications / f"{configuration.application_id}.desktop"
        self.icon = configuration.data_home / "icons" / "hicolor" / ICON_SIZE / "apps" / f"{configuration.application_id}.png"

    def runs_from_appimage(self) -> bool:
        return self.configuration.appimage is not None

    def execute(self) -> list[str]:
        """Returns what changed, in words, for the command line."""
        changed: list[str] = []
        appimage, appdir = self.configuration.appimage, self.configuration.appdir
        if appimage is not None and appdir is not None:
            if self.write_if_changed(self.icon, self.bundled(appdir, "png")):
                changed.append(f"icon {self.icon}")
            template = self.bundled(appdir, "desktop")
            if template is not None and self.write_if_changed(self.menu_entry, self.menu_entry_text(template.decode("utf-8"), appimage).encode("utf-8")):
                changed.append(f"application menu entry {self.menu_entry}")
            if changed:
                self.refresh_menus()
        if self.register_switch_shortcut.ensure():
            changed.append("profile switcher shortcut, autostart and D-Bus activation")
        # Installed early: GNOME Shell only loads a new extension at the next login.
        if self.desktop.is_any("gnome") and self.gnome_windows.install():
            changed.append("Chameleon GNOME Shell extension (active from the next login)")
        return changed

    def bundled(self, appdir: Path, extension: str) -> bytes | None:
        path = appdir / f"{self.configuration.application_id}.{extension}"
        return path.read_bytes() if path.is_file() else None

    def menu_entry_text(self, template: str, appimage: Path) -> str:
        lines: list[str] = []
        for line in template.splitlines():
            if line.startswith("Exec="):
                line = f"Exec={self.exec_argument(str(appimage))}"
            elif line.startswith(("TryExec=", "X-AppImage-Version=")):
                continue
            lines.append(line)
            if line.startswith("Exec="):
                lines += [f"TryExec={appimage}", f"X-AppImage-Version={self.configuration.version}"]
        return "\n".join(lines) + "\n"

    def exec_argument(self, value: str) -> str:
        if not any(character in value for character in (" ", "\t", "'", *EXEC_RESERVED)):
            return value
        escaped = "".join(f"\\{character}" if character in EXEC_RESERVED else character for character in value)
        return f'"{escaped}"'

    def write_if_changed(self, path: Path, content: bytes | None) -> bool:
        if content is None or (path.is_file() and path.read_bytes() == content):
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return True

    def refresh_menus(self) -> None:
        """Most menus watch the folder on their own; these tools cover the ones that keep a cache."""
        if self.command_runner.exists("update-desktop-database"):
            self.command_runner.run(["update-desktop-database", str(self.applications)])
        for tool in ("kbuildsycoca6", "kbuildsycoca5"):
            if self.command_runner.exists(tool):
                self.command_runner.run([tool])
                break
