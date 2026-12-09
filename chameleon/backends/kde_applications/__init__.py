from pathlib import Path

from ...configuration import Configuration
from ...environment import CommandRunner, IniEditor, OpenWindows
from ...formatting import FontFormatter
from ...models import Appearance, Desktop, ToolkitChoices
from ..kde_scheme_writer import KdeSchemeWriter
from .open_dolphin import OpenDolphin


KDE_PORTAL_SERVICE = "plasma-xdg-desktop-portal-kde.service"
AUTOMATIC_LOOK_AND_FEEL = "AutomaticLookAndFeel"
# KGlobalSettings::ChangeType values.
PALETTE_CHANGED = 0
ICON_CHANGED = 4


class KdeApplications:
    """KDE apps (Dolphin, Kate, Okular…) read kdeglobals on every desktop, not only inside Plasma."""

    key = "kde_applications"
    label = "KDE applications outside Plasma"
    description = "~/.config/kdeglobals plus a generated Chameleon color scheme: colors, accent, icon theme, widget style and fonts used by Dolphin, Kate and every Qt app on the KDE platform theme."

    def __init__(
        self,
        configuration: Configuration,
        desktop: Desktop,
        ini_editor: IniEditor,
        font_formatter: FontFormatter,
        scheme_writer: KdeSchemeWriter,
        command_runner: CommandRunner,
        open_windows: OpenWindows,
    ) -> None:
        self.open_windows = open_windows
        self.path = configuration.config_home / "kdeglobals"
        self.icon_cache = configuration.cache_home / "icon-cache.kcache"
        self.desktop = desktop
        self.ini_editor = ini_editor
        self.font_formatter = font_formatter
        self.scheme_writer = scheme_writer
        self.command_runner = command_runner
        self.open_dolphin = OpenDolphin(command_runner, ini_editor, configuration.config_home / "dolphinrc")

    def is_available(self) -> bool:
        # Inside Plasma the kde_plasma target owns kdeglobals through Plasma's own tools.
        return not self.desktop.is_any("kde")

    def managed_files(self) -> list[Path]:
        return [self.path, *self.scheme_writer.active_files(self.path)]

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        self.notify_look_and_feel()
        self.icon_cache.unlink(missing_ok=True)
        self.notify_running_applications()
        self.restart_kde_dialogs()

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        previous = self.ini_editor.read(self.path)
        previous_icons = previous.get("Icons", {}).get("Theme", "")
        previous_scheme = previous.get("General", {}).get("ColorScheme", "")
        _name, scheme = self.scheme_writer.write(toolkits.kde_color_scheme, appearance.colors.accent)
        sections = self.kdeglobals_sections(scheme)
        self.merge(sections, "General", self.general_values(appearance))
        icon_theme = toolkits.qt_icon_theme or appearance.icons.theme
        if icon_theme:
            self.merge(sections, "Icons", {"Theme": icon_theme})
        kde = self.ini_editor.read(self.path).get("KDE", {})
        automatic_look_and_feel = kde.get(AUTOMATIC_LOOK_AND_FEEL, "").lower() in ("true", "on", "yes", "1")
        settings: dict[str, str | None] = {"widgetStyle": toolkits.qt_style}
        if automatic_look_and_feel:
            # KDED also starts outside Plasma and can replace the profile with its scheduled global theme.
            settings[AUTOMATIC_LOOK_AND_FEEL] = "false"
        self.merge(sections, "KDE", settings)
        self.merge(sections, "WM", {"activeFont": self.font_formatter.qt6(appearance.fonts.window_title)})
        self.ini_editor.update_sections(self.path, sections)
        if automatic_look_and_feel:
            self.notify_look_and_feel()
        self.icon_cache.unlink(missing_ok=True)
        self.notify_running_applications()
        # Open Dolphin windows keep part of the old icons and colors (Places panel, panels with their own palette).
        # Where Chameleon sees the desktop's windows, the user decides which apps reopen; this covers the rest.
        look_changed = (icon_theme and icon_theme != previous_icons) or sections["General"].get("ColorScheme") != previous_scheme
        if look_changed and self.open_windows.available() is None:
            self.open_dolphin.reopen()
        self.restart_kde_dialogs()

    def notify_running_applications(self) -> None:
        """Outside Plasma nothing else tells open KDE apps that kdeglobals changed, so they keep the old look, or
        mix it with the new one. Icons are recolored with the palette the app had when they reload, which lags one
        step behind on the first round: the second round brings palette and icons in line."""
        for _round in range(2):
            self.emit_global_change(PALETTE_CHANGED)
            self.emit_global_change(ICON_CHANGED)
            self.command_runner.run(["gdbus", "emit", "--session", "--object-path", "/KIconLoader", "--signal", "org.kde.KIconLoader.iconChanged", "0"])

    def emit_global_change(self, change: int) -> None:
        self.command_runner.run(["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings", "--signal", "org.kde.KGlobalSettings.notifyChange", str(change), "0"])

    def notify_look_and_feel(self) -> None:
        # KConfigWatcher expects the changed keys as byte arrays and reloads kdeglobals on this signal.
        key_bytes = ", ".join(str(byte) for byte in AUTOMATIC_LOOK_AND_FEEL.encode("ascii"))
        self.command_runner.run([
            "gdbus", "emit", "--session", "--object-path", "/kdeglobals",
            "--signal", "org.kde.kconfig.notify.ConfigChanged", f"@a{{saay}} {{'KDE': [[{key_bytes}]]}}",
        ])

    def restart_kde_dialogs(self) -> None:
        """Outside Plasma nothing tells running KDE processes that the scheme changed, and the KDE portal that draws
        file dialogs lives for the whole session; restarting it makes the next dialog use the new colors."""
        self.command_runner.run(["systemctl", "--user", "--no-block", "try-restart", KDE_PORTAL_SERVICE])

    def kdeglobals_sections(self, scheme: dict[str, dict[str, str]]) -> dict[str, dict[str, str | None]]:
        """Older readers still take colors from kdeglobals, so the groups are mirrored there; the stale hash would make
        Plasma tools think the scheme changed behind their back."""
        sections: dict[str, dict[str, str | None]] = {
            section: dict(values) for section, values in scheme.items() if section.startswith(("Colors:", "ColorEffects:", "WM"))
        }
        general = scheme.get("General", {})
        sections["General"] = {
            "ColorScheme": general.get("ColorScheme"),
            "AccentColor": general.get("AccentColor"),
            "LastUsedCustomAccentColor": general.get("LastUsedCustomAccentColor"),
            "ColorSchemeHash": None,
        }
        return sections

    def general_values(self, appearance: Appearance) -> dict[str, str | None]:
        fonts = appearance.fonts
        interface = self.font_formatter.qt6(fonts.interface)
        return {
            "font": interface,
            "menuFont": interface,
            "toolBarFont": interface,
            "fixed": self.font_formatter.qt6(fonts.monospace),
            "XftAntialias": "false" if fonts.antialiasing == "none" else "true",
            "XftHintStyle": self.font_formatter.hint_style(fonts.hinting),
            "XftSubPixel": self.font_formatter.xft_rgba(fonts.antialiasing),
        }

    def merge(self, sections: dict[str, dict[str, str | None]], section: str, values: dict[str, str | None]) -> None:
        sections.setdefault(section, {}).update(values)
