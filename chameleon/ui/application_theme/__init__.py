from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from ...models import Appearance
from ...palette import ColorMath
from ...synchronization import Synchronization
from ..scheme_palette import SchemeColors, SchemePalette
from ..style_sheet import STYLE_SHEET

# How much of their own opacity the sidebar and section cards keep over a translucent window.
LAYER = 0.4


class ApplicationTheme:
    """Chameleon is a Qt app too: it wears the Qt color scheme, accent color and interface font it applies, from
    the moment it opens and again right after every Apply, without restarting."""

    def __init__(self, synchronization: Synchronization, scheme_palette: SchemePalette, color_math: ColorMath) -> None:
        self.synchronization = synchronization
        self.scheme_palette = scheme_palette
        self.color_math = color_math

    def apply(self, application: QApplication, appearance: Appearance) -> None:
        toolkits = self.synchronization.toolkits(appearance)
        colors = self.scheme_palette.qt(appearance, toolkits.kde_color_scheme, toolkits.qt_dark)
        style = QStyleFactory.create("Fusion")
        if style is not None:
            application.setStyle(style)
        application.setPalette(self.palette(colors))
        font = QFont(appearance.fonts.interface.family)
        font.setPointSizeF(max(1.0, appearance.fonts.interface.size * appearance.fonts.scaling))
        application.setFont(font)
        alpha = toolkits.palette.alpha if toolkits.palette is not None and toolkits.palette.translucent else 1.0
        application.setStyleSheet(STYLE_SHEET + self.surface_rules(colors, toolkits.qt_dark, alpha))

    def surface_rules(self, colors: SchemeColors, dark: bool, alpha: float) -> str:
        """The main window paints its own background, at the scheme's opacity: Chameleon draws itself with Qt's own
        style, which cannot make windows see-through, so a translucent scheme reaches it this way. The sidebar sits a
        step darker than the window and sections on a card of the surface color, both as light layers over it when
        translucent, as GTK and Kvantum draw them; pages let the window through. Dialogs and menus stay solid."""
        sidebar = self.color_math.mix(colors.window, "#000000", 0.22 if dark else 0.06)
        layer = LAYER if alpha < 1.0 else 1.0
        return (
            f"\nQWidget#chameleonSurface {{ background: {self.rgba(colors.window, alpha)}; }}"
            f"\nQFrame#sidebar {{ background: {self.rgba(sidebar, layer)}; }}"
            f"\nQFrame#formSection {{ background: {self.rgba(colors.base, layer)}; }}"
            # Lists in the window; drop-down lists are list views in popups of their own and stay solid.
            f"\nQWidget#chameleonSurface QListWidget, QWidget#chameleonSurface QTreeWidget, QWidget#chameleonSurface QTableWidget"
            f" {{ background: {self.rgba(colors.base, layer)}; }}"
            "\nQWidget#chameleonSurface QListWidget#navigation { background: transparent; }"
            "\nQScrollArea#page, QScrollArea#page > QWidget, QScrollArea#page > QWidget > QWidget { background: transparent; }\n"
        )

    def rgba(self, color: str, alpha: float) -> str:
        red, green, blue = self.color_math.to_rgb(color)
        return f"rgba({red}, {green}, {blue}, {round(alpha * 255)})"

    def palette(self, c: SchemeColors) -> QPalette:
        math = self.color_math
        roles: dict[QPalette.ColorRole, str] = {
            QPalette.ColorRole.Window: c.window,
            QPalette.ColorRole.WindowText: c.window_text,
            QPalette.ColorRole.Base: c.base,
            QPalette.ColorRole.AlternateBase: math.mix(c.base, c.text, 0.04),
            QPalette.ColorRole.Text: c.text,
            QPalette.ColorRole.Button: c.button,
            QPalette.ColorRole.ButtonText: c.button_text,
            QPalette.ColorRole.BrightText: "#ffffff",
            QPalette.ColorRole.Highlight: c.accent,
            QPalette.ColorRole.HighlightedText: c.accent_text,
            QPalette.ColorRole.Link: c.accent,
            QPalette.ColorRole.ToolTipBase: c.header,
            QPalette.ColorRole.ToolTipText: c.header_text,
            QPalette.ColorRole.PlaceholderText: math.mix(c.text, c.base, 0.45),
            QPalette.ColorRole.Light: math.mix(c.button, "#ffffff", 0.2),
            QPalette.ColorRole.Midlight: math.mix(c.button, c.border, 0.5),
            QPalette.ColorRole.Mid: c.border,
            QPalette.ColorRole.Dark: math.mix(c.border, "#000000", 0.3),
            QPalette.ColorRole.Shadow: "#000000",
        }
        palette = QPalette()
        for role, value in roles.items():
            palette.setColor(role, QColor(value))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(math.mix(roles[role], roles[QPalette.ColorRole.Window], 0.55)))
        return palette
