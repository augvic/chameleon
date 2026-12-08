from pathlib import Path

from ....configuration import Configuration
from ....environment import CommandRunner

SUPPORTED_EXTENSIONS = frozenset({".otf", ".ttf", ".otc", ".ttc"})


class SystemFont:
    """Finds the chosen interface font's files when it is installed only for this user."""

    def __init__(self, configuration: Configuration, command_runner: CommandRunner) -> None:
        self.user_roots = (configuration.home, configuration.data_home / "fonts")
        self.copied_fonts = configuration.system_root / "usr/local/share/fonts/chameleon-login"
        self.command_runner = command_runner

    def files_to_copy(self, family: str) -> list[Path]:
        if not self.command_runner.exists("fc-list"):
            return []
        result = self.command_runner.run(["fc-list", "-f", "%{family}\t%{file}\n"])
        if not result.succeeded:
            return []
        matches: set[Path] = set()
        name = family.casefold()
        for line in result.stdout.splitlines():
            families, separator, filename = line.partition("\t")
            if not separator or name not in (part.strip().casefold() for part in families.split(",")):
                continue
            path = Path(filename)
            if path.is_absolute() and not path.is_relative_to(self.copied_fonts) and path.is_file():
                matches.add(path)
        if any(not any(path.is_relative_to(root) for root in self.user_roots) for path in matches):
            return []
        return sorted(path for path in matches if path.suffix.lower() in SUPPORTED_EXTENSIONS)
