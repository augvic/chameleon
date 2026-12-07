import configparser
import re
import shutil
from pathlib import Path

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
        self.name = configuration.derived_icon_theme_name
        self.target = configuration.data_home / "icons" / self.name
        self.icon_themes = icon_themes
        self.svg_recolorer = svg_recolorer
        self.command_runner = command_runner

    def build(self, base_theme: str, color: str) -> str:
        if base_theme == self.name:
            raise SafeError("Choose a regular icon theme as the base for folder colors.")
        if self.is_current(base_theme, color):
            return self.name
        self.clear_previous()
        sections: dict[str, dict[str, str]] = {}
        written: set[str] = set()
        for theme_name in self.icon_themes.inheritance_chain(base_theme):
            if theme_name == "hicolor":
                continue
            for location in self.icon_themes.locations(theme_name):
                self.copy_theme_folders(location, color, sections, written)
            if written:
                # Parent themes use other directory layouts and sizes; mixing them in makes apps pick the parent's folders.
                break
        if not written:
            shutil.rmtree(self.target, ignore_errors=True)
            raise SafeError(f"The icon theme '{base_theme}' has no SVG folder icons that can be recolored.")
        self.write_index(base_theme, color, sections)
        self.command_runner.run(["gtk-update-icon-cache", "-f", "-t", str(self.target)])
        return self.name

    def is_current(self, base_theme: str, color: str) -> bool:
        """The derived theme already has these folders, so rebuilding it would only cost time."""
        index = self.target / "index.theme"
        if not index.is_file():
            return False
        text = index.read_text(encoding="utf-8", errors="replace")
        return f"X-Chameleon-Base={base_theme}\n" in text and f"X-Chameleon-Color={color}\n" in text

    def clear_previous(self) -> None:
        index = self.target / "index.theme"
        if self.target.exists() and index.is_file() and "X-Chameleon-Base" in index.read_text(encoding="utf-8", errors="replace"):
            shutil.rmtree(self.target)
        self.target.mkdir(parents=True, exist_ok=True)

    def copy_theme_folders(self, location: Path, color: str, sections: dict[str, dict[str, str]], written: set[str]) -> None:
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
                if self.write_recolored(source, self.target / directory / source.name, color):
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

    def write_index(self, base_theme: str, color: str, sections: dict[str, dict[str, str]]) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str  # type: ignore[assignment, method-assign]
        parser["Icon Theme"] = {
            "Name": self.name,
            "Comment": f"{base_theme} with folders recolored by Chameleon",
            "Inherits": f"{base_theme},hicolor",
            "Directories": ",".join(sorted(sections)),
            "X-Chameleon-Base": base_theme,
            "X-Chameleon-Color": color,
        }
        for directory, values in sorted(sections.items()):
            parser[directory] = values
        with (self.target / "index.theme").open("w", encoding="utf-8") as handle:
            parser.write(handle, space_around_delimiters=False)
