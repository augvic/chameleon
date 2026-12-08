import configparser
import hashlib
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from ....catalog import IconThemes
from ....configuration import Configuration
from ....environment import CommandRunner
from ....errors import SafeError
from ....palette import SvgRecolorer

COLOR_VARIANT = re.compile(
    r"^folder-(adwaita|black|blue|bluegrey|breeze|brown|carmine|cyan|darkcyan|deeporange|green|grey|indigo|magenta|"
    r"nordic|orange|palebrown|paleorange|pink|red|teal|violet|white|yaru|yellow)(-|\.)"
)
FOLDER_PREFIXES = ("folder", "user-home", "user-desktop", "user-bookmarks", "inode-directory", "network-workgroup")


class FolderThemeBuilder:
    """Generates a small icon theme that inherits the chosen one and only overrides its folder icons, recolored."""

    def __init__(self, configuration: Configuration, icon_themes: IconThemes, svg_recolorer: SvgRecolorer, command_runner: CommandRunner) -> None:
        self.prefix = configuration.derived_icon_theme_name
        self.directory = configuration.data_home / "icons"
        self.icon_themes = icon_themes
        self.svg_recolorer = svg_recolorer
        self.command_runner = command_runner

    def build(self, base_theme: str, color: str) -> str:
        if base_theme == self.prefix or self.icon_themes.generated_base(base_theme):
            raise SafeError("Choose a regular icon theme as the base for folder colors.")
        digest = hashlib.sha256(f"{base_theme}\0{color}".encode("utf-8")).hexdigest()[:16]
        target = self.directory / f"{self.prefix}-{digest}"
        if self.matches(target, base_theme, color):
            return target.name

        # The previous theme may still be in use. Publish the new one only once its files and index are ready.
        self.directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".chameleon-", dir=self.directory) as staging:
            theme = Path(staging) / target.name
            theme.mkdir()
            self.build_theme(theme, base_theme, color)
            try:
                theme.rename(target)
            except OSError as error:
                if not self.matches(target, base_theme, color):
                    raise SafeError(f"Could not publish the folder colors for '{base_theme}': {error.strerror}.") from error
        return target.name

    def build_theme(self, theme: Path, base_theme: str, color: str) -> None:
        sections: dict[str, dict[str, str]] = {}
        written: set[str] = set()
        for theme_name in self.icon_themes.inheritance_chain(base_theme):
            if theme_name == "hicolor":
                continue
            for location in self.icon_themes.locations(theme_name):
                self.copy_theme_folders(location, theme, color, sections, written)
            if written:
                # Parent themes use other directory layouts and sizes; mixing them in makes apps pick the parent's folders.
                break
        if not written:
            raise SafeError(f"The icon theme '{base_theme}' has no SVG folder icons that can be recolored.")
        self.write_index(theme, base_theme, color, sections)
        self.command_runner.run(["gtk-update-icon-cache", "-f", "-t", str(theme)])

    def matches(self, theme: Path, base_theme: str, color: str) -> bool:
        index = self.icon_themes.read_index(theme)
        return (
            index is not None
            and index.get("Icon Theme", "X-Chameleon-Base", fallback="") == base_theme
            and index.get("Icon Theme", "X-Chameleon-Color", fallback="") == color
        )

    def copy_theme_folders(self, location: Path, theme: Path, color: str, sections: dict[str, dict[str, str]], written: set[str]) -> None:
        index = self.icon_themes.read_index(location)
        if index is None:
            return
        raw_directories = index.get("Icon Theme", "Directories", fallback="") + "," + index.get("Icon Theme", "ScaledDirectories", fallback="")
        for directory in (entry.strip() for entry in raw_directories.split(",") if entry.strip()):
            if not index.has_section(directory) or index.get(directory, "Context", fallback="") != "Places":
                continue
            for source in sorted((location / directory).glob("*.svg")):
                relative = f"{directory}/{source.name}"
                if relative in written or not self.is_folder_icon(source.name):
                    continue
                if self.write_recolored(source, theme / directory / source.name, color):
                    written.add(relative)
                    sections[directory] = dict(index.items(directory))

    def is_folder_icon(self, file_name: str) -> bool:
        return file_name.startswith(FOLDER_PREFIXES) and COLOR_VARIANT.match(file_name) is None

    def write_recolored(self, source: Path, destination: Path, color: str) -> bool:
        try:
            svg = source.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return False
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.svg_recolorer.recolor(svg, color), encoding="utf-8")
        return True

    def write_index(self, theme: Path, base_theme: str, color: str, sections: dict[str, dict[str, str]]) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str  # type: ignore[assignment, method-assign]
        parser["Icon Theme"] = {
            "Name": theme.name,
            "Comment": f"{base_theme} with folders recolored by Chameleon",
            "Inherits": f"{base_theme},hicolor",
            "Directories": ",".join(sorted(sections)),
            "X-Chameleon-Base": base_theme,
            "X-Chameleon-Color": color,
        }
        for directory, values in sorted(sections.items()):
            parser[directory] = values
        with (theme / "index.theme").open("w", encoding="utf-8") as handle:
            parser.write(handle, space_around_delimiters=False)
