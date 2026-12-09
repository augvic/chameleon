from pathlib import Path

from ...configuration import Configuration

STYLE_PLUGINS = (
    Path("/usr/lib/qt6/plugins/styles/libkvantum.so"),
    Path("/usr/lib64/qt6/plugins/styles/libkvantum.so"),
    Path("/usr/lib/x86_64-linux-gnu/qt6/plugins/styles/libkvantum.so"),
)


class KvantumThemes:
    """Installed Kvantum themes. Each ships a KDE color scheme of the same name."""

    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def roots(self) -> list[Path]:
        roots = [self.configuration.config_home / "Kvantum"]
        roots += [directory / "Kvantum" for directory in self.configuration.data_dirs]
        return [root for root in roots if root.is_dir()]

    def available(self) -> list[str]:
        names: set[str] = set()
        for root in self.roots():
            names.update(candidate.name for candidate in root.iterdir() if candidate.is_dir() and any(candidate.glob("*.kvconfig")))
        return sorted(names, key=str.lower)

    def find(self, name: str) -> Path | None:
        """The folder of an installed theme: the first root that has it, so the user's own copy wins."""
        for root in self.roots():
            folder = root / name
            if (folder / f"{name}.kvconfig").is_file():
                return folder
        return None

    def style_installed(self) -> bool:
        return any(plugin.exists() for plugin in STYLE_PLUGINS)
