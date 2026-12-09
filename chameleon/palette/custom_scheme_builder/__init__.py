from ...models import CustomScheme
from ..color_math import ColorMath

Sections = dict[str, dict[str, str]]
# The backgrounds a translucent scheme lets the desktop show through: windows, views, header bars, sidebars and
# cards. Popovers, menus and dialogs stay solid, as they float over other content they need to hide.
GLASS = frozenset({
    "window_bg_color", "view_bg_color", "headerbar_bg_color", "headerbar_backdrop_color", "sidebar_bg_color", "sidebar_backdrop_color",
    "secondary_sidebar_bg_color", "card_bg_color", "theme_bg_color", "theme_base_color", "theme_unfocused_bg_color", "theme_unfocused_base_color",
})
STATUS_COLORS = {"ForegroundNegative": "#da4453", "ForegroundNeutral": "#f67400", "ForegroundPositive": "#27ae60"}


class CustomSchemeBuilder:
    """Expands a custom scheme's four colors into everything each toolkit needs: the named colors libadwaita and
    GTK 3's Adwaita read, and every group of a KDE color scheme."""

    def __init__(self, color_math: ColorMath) -> None:
        self.color_math = color_math

    def is_dark(self, scheme: CustomScheme) -> bool:
        return self.color_math.luminance(scheme.background) < 0.18

    def button(self, scheme: CustomScheme) -> str:
        return self.color_math.mix(scheme.surface, scheme.text, 0.1)

    def border(self, scheme: CustomScheme) -> str:
        return self.color_math.mix(scheme.background, scheme.text, 0.18)

    def muted_text(self, scheme: CustomScheme) -> str:
        return self.color_math.mix(scheme.text, scheme.background, 0.4)

    def header_text(self, scheme: CustomScheme) -> str:
        """Header bars can be very different from the window, so their text gets whichever color reads best."""
        text_contrast = abs(self.color_math.luminance(scheme.header) - self.color_math.luminance(scheme.text))
        return scheme.text if text_contrast > 0.35 else self.color_math.readable_foreground(scheme.header)

    def glass(self, colors: dict[str, str], scheme: CustomScheme) -> dict[str, str]:
        """The scheme's colors with the backgrounds in GLASS at the scheme's opacity, as rgba() both GTK 3 and GTK 4
        read, in named colors and CSS variables alike."""
        if not scheme.translucent:
            return colors
        return {name: self.rgba(value, scheme.alpha) if name in GLASS else value for name, value in colors.items()}

    def rgba(self, color: str, alpha: float) -> str:
        red, green, blue = (round(channel) for channel in self.color_math.to_rgb(color))
        return f"rgba({red}, {green}, {blue}, {alpha:.2f})"

    def gtk4_rules(self, scheme: CustomScheme) -> list[str]:
        named = self.glass(self.libadwaita_colors(scheme), scheme)
        rules = [f"@define-color {name} {value};" for name, value in named.items()]
        variables = " ".join(f"--{name.replace('_', '-')}: {value};" for name, value in named.items())
        rules.append(f":root {{ {variables} }}")
        return rules

    def gtk3_rules(self, scheme: CustomScheme) -> list[str]:
        colors = {
            "theme_bg_color": scheme.background,
            "theme_fg_color": scheme.text,
            "theme_base_color": scheme.surface,
            "theme_text_color": scheme.text,
            "theme_unfocused_bg_color": scheme.background,
            "theme_unfocused_fg_color": scheme.text,
            "theme_unfocused_base_color": scheme.surface,
            "theme_unfocused_text_color": scheme.text,
            "insensitive_bg_color": scheme.background,
            "insensitive_fg_color": self.muted_text(scheme),
            "borders": self.border(scheme),
            "unfocused_borders": self.border(scheme),
            **self.libadwaita_colors(scheme),
        }
        return [f"@define-color {name} {value};" for name, value in self.glass(colors, scheme).items()]

    def libadwaita_colors(self, scheme: CustomScheme) -> dict[str, str]:
        header_text = self.header_text(scheme)
        return {
            "window_bg_color": scheme.background,
            "window_fg_color": scheme.text,
            "view_bg_color": scheme.surface,
            "view_fg_color": scheme.text,
            "headerbar_bg_color": scheme.header,
            "headerbar_fg_color": header_text,
            "headerbar_backdrop_color": scheme.background,
            "sidebar_bg_color": scheme.header,
            "sidebar_fg_color": header_text,
            "sidebar_backdrop_color": scheme.background,
            "secondary_sidebar_bg_color": self.color_math.mix(scheme.header, scheme.background, 0.5),
            "secondary_sidebar_fg_color": header_text,
            "card_bg_color": scheme.surface,
            "card_fg_color": scheme.text,
            "dialog_bg_color": scheme.background,
            "dialog_fg_color": scheme.text,
            "popover_bg_color": scheme.surface,
            "popover_fg_color": scheme.text,
            "thumbnail_bg_color": scheme.surface,
            "thumbnail_fg_color": scheme.text,
        }

    def kde_sections(self, scheme: CustomScheme) -> Sections:
        header_text = self.header_text(scheme)
        groups = {
            "Colors:Window": (scheme.background, scheme.text),
            "Colors:View": (scheme.surface, scheme.text),
            "Colors:Button": (self.button(scheme), scheme.text),
            "Colors:Selection": (scheme.text, scheme.background),
            "Colors:Tooltip": (scheme.header, header_text),
            "Colors:Complementary": (scheme.header, header_text),
            "Colors:Header": (scheme.header, header_text),
            "Colors:Header][Inactive": (scheme.background, scheme.text),
        }
        sections: Sections = {
            "ColorEffects:Disabled": {"ColorEffect": "0", "ContrastAmount": "0.65", "ContrastEffect": "1", "IntensityAmount": "0.1", "IntensityEffect": "2"},
            "ColorEffects:Inactive": {"ChangeSelectionColor": "true", "Enable": "false"},
        }
        for group, (background, foreground) in groups.items():
            sections[group] = self.group(background, foreground, scheme)
        sections["General"] = {"ColorScheme": scheme.kde_name, "Name": f"{scheme.name} (Custom)"}
        sections["WM"] = {
            "activeBackground": self.color_math.to_kde(scheme.header),
            "activeForeground": self.color_math.to_kde(header_text),
            "inactiveBackground": self.color_math.to_kde(scheme.background),
            "inactiveForeground": self.color_math.to_kde(self.muted_text(scheme)),
        }
        return sections

    def group(self, background: str, foreground: str, scheme: CustomScheme) -> dict[str, str]:
        math = self.color_math
        values = {
            "BackgroundNormal": math.to_kde(background),
            "BackgroundAlternate": math.to_kde(math.mix(background, foreground, 0.05)),
            "ForegroundNormal": math.to_kde(foreground),
            "ForegroundInactive": math.to_kde(math.mix(foreground, background, 0.4)),
            "ForegroundActive": math.to_kde(foreground),
            "ForegroundLink": math.to_kde("#3daee9"),
            "ForegroundVisited": math.to_kde("#9b59b6"),
            "DecorationFocus": math.to_kde(self.border(scheme)),
            "DecorationHover": math.to_kde(self.border(scheme)),
        }
        values.update({key: math.to_kde(color) for key, color in STATUS_COLORS.items()})
        return values

    def render_kde(self, sections: Sections) -> str:
        return "\n".join(f"[{section}]\n" + "".join(f"{key}={value}\n" for key, value in values.items()) for section, values in sections.items())
