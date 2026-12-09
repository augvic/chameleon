from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner, IniEditor
from ...formatting import FontFormatter
from ...models import Appearance, Desktop, ToolkitChoices
from ...palette import QtPaletteBuilder

FILE_CHOOSER = "org.freedesktop.impl.portal.FileChooser"


class QtCt:
    """qt5ct / qt6ct: how Qt applications are themed outside KDE Plasma."""

    def __init__(
        self,
        version: int,
        configuration: Configuration,
        desktop: Desktop,
        command_runner: CommandRunner,
        ini_editor: IniEditor,
        font_formatter: FontFormatter,
        palette_builder: QtPaletteBuilder,
    ) -> None:
        self.version = version
        self.key = f"qt{version}ct"
        self.label = f"Qt {version} (qt{version}ct)"
        self.description = f"~/.config/qt{version}ct: style, icons, fonts and a palette generated from the color scheme and accent color. Always kept up to date; Qt apps use it when the platform theme is qt{version}ct."
        self.directory = configuration.config_home / f"qt{version}ct"
        self.desktop = desktop
        self.command_runner = command_runner
        self.ini_editor = ini_editor
        self.font_formatter = font_formatter
        self.palette_builder = palette_builder

    @property
    def configuration_file(self) -> Path:
        return self.directory / f"qt{self.version}ct.conf"

    @property
    def scheme_file(self) -> Path:
        return self.directory / "colors" / "Chameleon.conf"

    def is_available(self) -> bool:
        # Written even when qt5ct/qt6ct is not in use, so switching the platform theme to it later already matches.
        return True

    def managed_files(self) -> list[Path]:
        return [self.configuration_file, self.scheme_file]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.scheme_file.parent.mkdir(parents=True, exist_ok=True)
        self.scheme_file.write_text(self.palette_builder.qt_ct_scheme(toolkits.qt_dark, appearance.colors.accent), encoding="utf-8")
        self.ini_editor.update(self.configuration_file, "Appearance", self.appearance_values(appearance, toolkits))
        self.ini_editor.update(self.configuration_file, "Fonts", self.font_values(appearance))

    def appearance_values(self, appearance: Appearance, toolkits: ToolkitChoices) -> dict[str, str | None]:
        uses_portal = bool(appearance.portals.interfaces.get(FILE_CHOOSER) or appearance.portals.default)
        return {
            "style": toolkits.qt_style,
            "icon_theme": toolkits.qt_icon_theme or appearance.icons.theme or None,
            "custom_palette": "true",
            "color_scheme_path": str(self.scheme_file),
            "standard_dialogs": "xdgdesktopportal" if uses_portal else "default",
        }

    def font_values(self, appearance: Appearance) -> dict[str, str | None]:
        formatter = self.font_formatter.qt6 if self.version == 6 else self.font_formatter.qt5
        return {
            "general": f'"{formatter(appearance.fonts.interface)}"',
            "fixed": f'"{formatter(appearance.fonts.monospace)}"',
        }
