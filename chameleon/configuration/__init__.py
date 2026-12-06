import os
from pathlib import Path


class Configuration:
    application_name: str = "Chameleon"
    application_id: str = "io.github.chameleon"
    version: str = "0.1.0"
    derived_icon_theme_name: str = "Chameleon-Folders"
    managed_marker: str = "chameleon"

    def __init__(self, environment: dict[str, str] | None = None) -> None:
        values = dict(os.environ) if environment is None else environment
        self.session_variables = values
        self.home = Path(values.get("HOME", str(Path.home())))
        self.config_home = self.resolve_xdg(values, "XDG_CONFIG_HOME", self.home / ".config")
        self.data_home = self.resolve_xdg(values, "XDG_DATA_HOME", self.home / ".local" / "share")
        self.data_dirs = self.resolve_data_dirs(values)
        self.cache_home = self.resolve_xdg(values, "XDG_CACHE_HOME", self.home / ".cache")
        self.application_data = self.data_home / "chameleon"
        self.backups_directory = self.application_data / "backups"
        self.profiles_directory = self.application_data / "profiles"
        self.log_file = self.application_data / "chameleon.log"
        self.session_qt_platform_theme = values.get("QT_QPA_PLATFORMTHEME", "")

    def resolve_xdg(self, values: dict[str, str], key: str, fallback: Path) -> Path:
        raw = values.get(key, "")
        return Path(raw) if raw.startswith("/") else fallback

    def resolve_data_dirs(self, values: dict[str, str]) -> list[Path]:
        raw = values.get("XDG_DATA_DIRS", "") or "/usr/local/share:/usr/share"
        return [Path(entry) for entry in raw.split(":") if entry.startswith("/")]

    def ensure_directories(self) -> None:
        for directory in (self.application_data, self.backups_directory, self.profiles_directory):
            directory.mkdir(parents=True, exist_ok=True)
