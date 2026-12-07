from ..color_math import ColorMath


class AccentStylesheet:
    """The GTK style rules that turn a theme's accent and selection colors into Chameleon's accent color."""

    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def gtk3_rules(self, accent_color: str) -> list[str]:
        accent = self.color_math.normalize(accent_color)
        foreground = self.color_math.readable_foreground(accent)
        return [
            f"@define-color theme_selected_bg_color {accent};",
            f"@define-color theme_selected_fg_color {foreground};",
            f"@define-color accent_color {accent};",
            f"@define-color accent_bg_color {accent};",
            f"@define-color accent_fg_color {foreground};",
        ]

    def gtk4_rules(self, accent_color: str) -> list[str]:
        accent = self.color_math.normalize(accent_color)
        foreground = self.color_math.readable_foreground(accent)
        return [
            f"@define-color accent_color {accent};",
            f"@define-color accent_bg_color {accent};",
            f"@define-color accent_fg_color {foreground};",
            f"@define-color theme_selected_bg_color {accent};",
            f":root {{ --accent-color: {accent}; --accent-bg-color: {accent}; --accent-fg-color: {foreground}; }}",
        ]
