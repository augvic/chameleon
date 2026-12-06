from ..color_math import ColorMath

ROLE_ORDER: tuple[str, ...] = (
    "WindowText", "Button", "Light", "Midlight", "Dark", "Mid", "Text", "BrightText", "ButtonText", "Base",
    "Window", "Shadow", "Highlight", "HighlightedText", "Link", "LinkVisited", "AlternateBase", "NoRole",
    "ToolTipBase", "ToolTipText", "PlaceholderText",
)
DISABLED_TEXT_ROLES = ("WindowText", "Text", "ButtonText", "PlaceholderText")


class QtPaletteBuilder:
    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def roles(self, dark: bool, selection: str) -> dict[str, str]:
        selection = self.color_math.normalize(selection)
        if dark:
            window, base, text, button = "#242424", "#1e1e1e", "#ffffff", "#353535"
        else:
            window, base, text, button = "#f6f5f4", "#ffffff", "#1f1f1f", "#ececec"
        return {
            "WindowText": text,
            "Button": button,
            "Light": self.color_math.mix(button, "#ffffff", 0.25),
            "Midlight": self.color_math.mix(button, "#ffffff", 0.12),
            "Dark": self.color_math.mix(button, "#000000", 0.35),
            "Mid": self.color_math.mix(button, "#000000", 0.2),
            "Text": text,
            "BrightText": "#ffffff",
            "ButtonText": text,
            "Base": base,
            "Window": window,
            "Shadow": "#000000",
            "Highlight": selection,
            "HighlightedText": self.color_math.readable_foreground(selection),
            "Link": self.color_math.mix(selection, text, 0.15),
            "LinkVisited": self.color_math.mix(selection, "#9141ac", 0.5),
            "AlternateBase": self.color_math.mix(base, text, 0.04),
            "NoRole": window,
            "ToolTipBase": self.color_math.mix(window, text, 0.08),
            "ToolTipText": text,
            "PlaceholderText": self.color_math.mix(text, base, 0.45),
        }

    def qt_ct_scheme(self, dark: bool, selection: str) -> str:
        active = self.roles(dark, selection)
        disabled = dict(active)
        for role in DISABLED_TEXT_ROLES:
            disabled[role] = self.color_math.mix(active[role], active["Window"], 0.55)
        disabled["Highlight"] = self.color_math.mix(active["Highlight"], active["Window"], 0.5)

        def serialize(colors: dict[str, str]) -> str:
            return ", ".join(self.color_math.to_qt_argb(colors[role]) for role in ROLE_ORDER)

        return (
            "[ColorScheme]\n"
            f"active_colors={serialize(active)}\n"
            f"disabled_colors={serialize(disabled)}\n"
            f"inactive_colors={serialize(active)}\n"
        )
