from pathlib import Path

from ...configuration import Configuration


class ThemeDirectories:
    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def theme_roots(self) -> list[Path]:
        roots = [self.configuration.home / ".themes", self.configuration.data_home / "themes"]
        roots += [directory / "themes" for directory in self.configuration.data_dirs]
        return self.unique_existing(roots)

    def icon_roots(self) -> list[Path]:
        roots = [self.configuration.home / ".icons", self.configuration.data_home / "icons"]
        roots += [directory / "icons" for directory in self.configuration.data_dirs]
        roots.append(Path("/usr/share/pixmaps"))
        return self.unique_existing(roots)

    def unique_existing(self, paths: list[Path]) -> list[Path]:
        seen: set[Path] = set()
        result: list[Path] = []
        for path in paths:
            if path.is_dir() and path not in seen:
                seen.add(path)
                result.append(path)
        return result
