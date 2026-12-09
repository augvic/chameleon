from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner
from ...formatting import FontFormatter
from ...models import Appearance, Desktop, ToolkitChoices


class Xsettings:
    key = "xsettings"
    label = "XSETTINGS (xsettingsd)"
    description = "~/.config/xsettingsd/xsettingsd.conf for X11/XWayland GTK apps on compositors without a settings daemon."

    def __init__(self, configuration: Configuration, desktop: Desktop, command_runner: CommandRunner, font_formatter: FontFormatter) -> None:
        self.path = configuration.config_home / "xsettingsd" / "xsettingsd.conf"
        self.desktop = desktop
        self.command_runner = command_runner
        self.font_formatter = font_formatter

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return [self.path]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        self.command_runner.run(["pkill", "-HUP", "xsettingsd"])

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(self.render(appearance, toolkits), encoding="utf-8")
        if not self.desktop.is_any("gnome", "kde"):
            self.command_runner.run(["pkill", "-HUP", "xsettingsd"])

    def render(self, appearance: Appearance, toolkits: ToolkitChoices) -> str:
        fonts = appearance.fonts
        entries: list[tuple[str, str]] = []
        entries.append(("Net/ThemeName", f'"{toolkits.live_gtk_theme}"'))
        if appearance.icons.theme:
            entries.append(("Net/IconThemeName", f'"{appearance.icons.theme}"'))
        if appearance.cursors.theme:
            entries.append(("Gtk/CursorThemeName", f'"{appearance.cursors.theme}"'))
        entries += [
            ("Gtk/CursorThemeSize", str(appearance.cursors.size)),
            ("Gtk/FontName", f'"{self.font_formatter.gtk(fonts.interface)}"'),
            ("Xft/Antialias", "0" if fonts.antialiasing == "none" else "1"),
            ("Xft/Hinting", "0" if fonts.hinting == "none" else "1"),
            ("Xft/HintStyle", f'"{self.font_formatter.hint_style(fonts.hinting)}"'),
            ("Xft/RGBA", f'"{self.font_formatter.xft_rgba(fonts.antialiasing)}"'),
            ("Xft/DPI", str(round(96 * 1024 * fonts.scaling))),
        ]
        return "".join(f"{key} {value}\n" for key, value in entries)
