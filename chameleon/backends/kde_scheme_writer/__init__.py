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
        self.composer = ColorSchemeComposer(kde_color_schemes, ini_editor, color_math)

    def generated_files(self) -> list[Path]:
        return sorted(self.directory.glob(f"{GENERATED_PREFIX}*.colors")) if self.directory.is_dir() else []

    def write(self, base: str, accent: str) -> tuple[str, Sections]:
        sections = self.composer.compose(base, accent)
        digest = hashlib.sha1(self.composer.render(sections).encode("utf-8")).hexdigest()[:8]
        name = f"{GENERATED_PREFIX}-{digest}"
        sections["General"].update({"Name": name, "ColorScheme": name})
        for stale in self.generated_files():
            if stale.stem != name:
                stale.unlink()
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / f"{name}.colors").write_text(self.composer.render(sections), encoding="utf-8")
        return name, sections
