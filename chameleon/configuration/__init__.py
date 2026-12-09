import os
import shlex
import sys
from pathlib import Path


class Configuration:
    application_name: str = "Chameleon"
    application_id: str = "io.github.chameleon"
    version: str = "0.9.0"
    derived_icon_theme_name: str = "Chameleon-Folders"
    managed_marker: str = "chameleon"
    switcher_bus_name: str = "io.github.chameleon.Switcher"
    switcher_object_path: str = "/io/github/chameleon/Switcher"

    def __init__(self, environment: dict[str, str] | None = None) -> None:
        values = dict(os.environ) if environment is None else environment
        self.session_variables = values
        self.system_root = Path(values.get("CHAMELEON_SYSTEM_ROOT", "/"))
        self.home = Path(values.get("HOME", str(Path.home())))
        self.config_home = self.resolve_xdg(values, "XDG_CONFIG_HOME", self.home / ".config")
        self.data_home = self.resolve_xdg(values, "XDG_DATA_HOME", self.home / ".local" / "share")
        self.data_dirs = self.resolve_data_dirs(values)
        self.cache_home = self.resolve_xdg(values, "XDG_CACHE_HOME", self.home / ".cache")
        self.application_data = self.data_home / "chameleon"
        self.backups_directory = self.application_data / "backups"
        self.profiles_directory = self.application_data / "profiles"
        self.log_file = self.application_data / "chameleon.log"
        self.wallpapers_directory = self.data_home / "backgrounds" / "chameleon"
        self.session_qt_platform_theme = values.get("QT_QPA_PLATFORMTHEME", "")
        self.preferences_file = self.application_data / "preferences.json"
        self.launch_command = self.resolve_launch_command(values)
        # Set by the AppImage runtime: the AppImage file itself, and the folder its contents are mounted at.
        self.appimage = Path(values["APPIMAGE"]) if values.get("APPIMAGE", "").startswith("/") else None
        self.appdir = Path(values["APPDIR"]) if values.get("APPDIR", "").startswith("/") else None

    def resolve_launch_command(self, values: dict[str, str]) -> list[str]:
        """How a desktop shortcut starts this same Chameleon: the AppImage, the frozen binary, or Python from source."""
        if values.get("APPIMAGE"):
            return [values["APPIMAGE"]]
        if getattr(sys, "frozen", False):
            return [sys.executable]
        source_root = Path(__file__).resolve().parents[2]
        return ["/usr/bin/env", f"PYTHONPATH={source_root}", sys.executable, "-m", "chameleon"]

    def shell_command(self, *arguments: str) -> str:
        return shlex.join([*self.launch_command, *arguments])

    def resolve_xdg(self, values: dict[str, str], key: str, fallback: Path) -> Path:
        raw = values.get(key, "")
        return Path(raw) if raw.startswith("/") else fallback

    def resolve_data_dirs(self, values: dict[str, str]) -> list[Path]:
        raw = values.get("XDG_DATA_DIRS", "") or "/usr/local/share:/usr/share"
        return [Path(entry) for entry in raw.split(":") if entry.startswith("/")]

    def ensure_directories(self) -> None:
        for directory in (self.application_data, self.backups_directory, self.profiles_directory):
            directory.mkdir(parents=True, exist_ok=True)
