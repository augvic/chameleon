from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from ...models import Appearance
from ...palette import ColorMath
from ...synchronization import Synchronization
from ..scheme_palette import SchemeColors, SchemePalette
from ..style_sheet import STYLE_SHEET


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
        application.setStyleSheet(STYLE_SHEET + self.sidebar_rule(colors, toolkits.qt_dark))

    def sidebar_rule(self, colors: SchemeColors, dark: bool) -> str:
        """The sidebar sits a step darker than the window, in light and dark schemes alike."""
        sidebar = self.color_math.mix(colors.window, "#000000", 0.22 if dark else 0.06)
        return f"\nQFrame#sidebar {{ background: {sidebar}; }}\n"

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
