from pathlib import Path

from ...environment import CommandRunner

PLUGIN_DIRECTORIES = (
    Path("/usr/lib/qt6/plugins/platformthemes"),
    Path("/usr/lib64/qt6/plugins/platformthemes"),
    Path("/usr/lib/x86_64-linux-gnu/qt6/plugins/platformthemes"),
)
KNOWN: tuple[tuple[str, str, str], ...] = (
    ("kde", "KDE (Plasma integration: kdeglobals colors, icons and dialogs)", "KDEPlasmaPlatformTheme6"),
    ("qt6ct", "qt6ct", "libqt6ct"),
    ("qt5ct", "qt5ct", "libqt5ct"),
    ("gtk3", "GTK 3 (native GTK dialogs)", "libqgtk3"),
    ("xdgdesktopportal", "XDG portal", "libqxdgdesktopportal"),
)


class QtPlatformThemes:
    """Which QT_QPA_PLATFORMTHEME values have a plugin installed on the host."""

    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner

    def installed(self) -> set[str]:
        plugins = {plugin.stem for directory in PLUGIN_DIRECTORIES if directory.is_dir() for plugin in directory.glob("*.so")}
        found = {key for key, _label, plugin in KNOWN if plugin in plugins}
        found.update(name for name in ("qt6ct", "qt5ct") if self.command_runner.exists(name))
        return found

    def available(self) -> list[tuple[str, str]]:
        installed = self.installed()
        choices = [(label, key) for key, label, _plugin in KNOWN if key in installed]
        return choices + [("Leave unset (Qt default)", "")]

    def recommended(self) -> str:
        installed = self.installed()
        return next((key for key in ("kde", "qt6ct", "qt5ct") if key in installed), "")
