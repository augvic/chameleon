from dataclasses import dataclass

from ...catalog import KdeColorSchemes
from ...models import Appearance, CustomScheme
from ...palette import ColorMath, CustomSchemeBuilder

ADWAITA: dict[bool, dict[str, str]] = {
    False: {"window": "#fafafb", "text": "#222226", "base": "#ffffff", "button": "#e8e8ea", "header": "#ebebed", "border": "#d0d0d4"},
    True: {"window": "#222226", "text": "#ffffff", "base": "#1d1d20", "button": "#3a3a3e", "header": "#2e2e32", "border": "#46464b"},
}


@dataclass(frozen=True)
class SchemeColors:
    window: str
    window_text: str
    base: str
    text: str
    button: str
    button_text: str
    header: str
    header_text: str
    accent: str
    accent_text: str
    border: str


class SchemePalette:
    """The concrete colors a GTK or Qt app shows for the draft: Adwaita's for GTK, the KDE scheme file's for Qt,
    both with the accent color."""

    def __init__(self, kde_color_schemes: KdeColorSchemes, color_math: ColorMath, custom_scheme_builder: CustomSchemeBuilder) -> None:
        self.kde_color_schemes = kde_color_schemes
        self.color_math = color_math
        self.custom_scheme_builder = custom_scheme_builder

    def gtk(self, appearance: Appearance, dark: bool, custom: CustomScheme | None = None) -> SchemeColors:
        if custom is not None:
            return self.custom(appearance, custom)
        adwaita = ADWAITA[dark]
        accent = self.color_math.normalize(appearance.colors.accent)
        return SchemeColors(
            window=adwaita["window"], window_text=adwaita["text"], base=adwaita["base"], text=adwaita["text"],
            button=adwaita["button"], button_text=adwaita["text"], header=adwaita["header"], header_text=adwaita["text"],
            accent=accent, accent_text=self.color_math.readable_foreground(accent), border=adwaita["border"],
        )

    def custom(self, appearance: Appearance, scheme: CustomScheme) -> SchemeColors:
        builder = self.custom_scheme_builder
        accent = self.color_math.normalize(appearance.colors.accent)
        return SchemeColors(
            window=scheme.background, window_text=scheme.text, base=scheme.surface, text=scheme.text,
            button=builder.button(scheme), button_text=scheme.text, header=scheme.header, header_text=builder.header_text(scheme),
            accent=accent, accent_text=self.color_math.readable_foreground(accent), border=builder.border(scheme),
        )

    def qt(self, appearance: Appearance, scheme: str, dark: bool) -> SchemeColors:
        groups = self.kde_color_schemes.read(scheme)
        fallback = ADWAITA[dark]

        def color(group: str, key: str, default: str) -> str:
            raw = groups.get(group, {}).get(key) or groups.get("Colors:Window", {}).get(key, "")
            channels = [channel.strip() for channel in raw.split(",")[:3]]
            if len(channels) == 3 and all(channel.isdigit() for channel in channels):
                return self.color_math.from_rgb((float(channels[0]), float(channels[1]), float(channels[2])))
            return default

        window = color("Colors:Window", "BackgroundNormal", fallback["window"])
        window_text = color("Colors:Window", "ForegroundNormal", fallback["text"])
        accent = self.color_math.normalize(appearance.colors.accent)
        return SchemeColors(
            window=window, window_text=window_text,
            base=color("Colors:View", "BackgroundNormal", fallback["base"]), text=color("Colors:View", "ForegroundNormal", window_text),
            button=color("Colors:Button", "BackgroundNormal", fallback["button"]), button_text=color("Colors:Button", "ForegroundNormal", window_text),
            header=color("Colors:Header", "BackgroundNormal", window), header_text=color("Colors:Header", "ForegroundNormal", window_text),
            accent=accent, accent_text=self.color_math.readable_foreground(accent), border=self.color_math.mix(window, window_text, 0.2),
        )
