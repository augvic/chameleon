import hashlib
from pathlib import Path

from ...catalog import KdeColorSchemes
from ...catalog.kde_color_schemes import GENERATED_PREFIX
from ...configuration import Configuration
from ...environment import IniEditor
from ...palette import ColorMath
from .color_scheme_composer import ColorSchemeComposer, Sections


class KdeSchemeWriter:
    """Writes the generated KDE color scheme both KDE targets point at.

    The file name carries a hash of its contents: Plasma ignores a request to apply the scheme that is already
    active, so a changed scheme must also be a differently named one."""

    def __init__(self, configuration: Configuration, kde_color_schemes: KdeColorSchemes, ini_editor: IniEditor, color_math: ColorMath) -> None:
        self.directory = configuration.data_home / "color-schemes"
        self.ini_editor = ini_editor
        self.composer = ColorSchemeComposer(kde_color_schemes, ini_editor, color_math)

    def active_files(self, kdeglobals: Path) -> list[Path]:
        name = self.ini_editor.read(kdeglobals).get("General", {}).get("ColorScheme", "")
        if name.startswith(f"{GENERATED_PREFIX}-") and Path(name).name == name:
            return [self.directory / f"{name}.colors"]
        return []

    def write(self, base: str, accent: str) -> tuple[str, Sections]:
        sections = self.composer.compose(base, accent)
        digest = hashlib.sha1(self.composer.render(sections).encode("utf-8")).hexdigest()[:8]
        name = f"{GENERATED_PREFIX}-{digest}"
        sections["General"].update({"Name": name, "ColorScheme": name})
        # Apps may still have the previous kdeglobals loaded when another profile is applied.
        path = self.directory / f"{name}.colors"
        text = self.composer.render(sections)
        if not path.is_file() or path.read_text(encoding="utf-8", errors="replace") != text:
            self.ini_editor.write_atomically(path, text)
        return name, sections
