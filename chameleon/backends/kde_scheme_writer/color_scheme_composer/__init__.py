from pathlib import Path

from ....catalog import KdeColorSchemes
from ....environment import IniEditor
from ....palette import ColorMath

COLOR_GROUPS = ("Colors:Window", "Colors:View", "Colors:Button", "Colors:Selection", "Colors:Tooltip", "Colors:Complementary", "Colors:Header")
Sections = dict[str, dict[str, str]]


class ColorSchemeComposer:
    """Builds a complete KDE color scheme from a base one, with Chameleon's accent color on top.

    KDE Frameworks 6 reads colors from the scheme file named in kdeglobals, not from kdeglobals itself, and many
    schemes (all of Kvantum's) leave out groups such as Header, which then fall back to light defaults."""

    def __init__(self, kde_color_schemes: KdeColorSchemes, ini_editor: IniEditor, color_math: ColorMath) -> None:
        self.kde_color_schemes = kde_color_schemes
        self.ini_editor = ini_editor
        self.color_math = color_math

    def compose(self, base: str, accent: str) -> Sections:
        path = self.kde_color_schemes.find(base)
        sections = self.scheme_sections(path) if path is not None else {}
        self.fill_missing_groups(sections)
        self.apply_accent(sections, accent)
        general = sections.setdefault("General", {})
        # The base's translated names would list the generated scheme as a second "Breeze Light" in KDE apps' menus.
        for key in [key for key in general if key.startswith("Name[")]:
            del general[key]
        general["X-Chameleon-Base"] = base
        return sections

    def scheme_sections(self, path: Path) -> Sections:
        return {section: dict(values) for section, values in self.ini_editor.read(path).items() if section}

    def fill_missing_groups(self, sections: Sections) -> None:
        window = sections.get("Colors:Window", {})
        for group in COLOR_GROUPS:
            sections[group] = {**window, **sections.get(group, {})}
        sections["Colors:Header][Inactive"] = {**sections["Colors:Header"], **sections.get("Colors:Header][Inactive", {})}

    def apply_accent(self, sections: Sections, accent: str) -> None:
        math = self.color_math
        accent_rgb = math.to_kde(accent)
        for group in (*COLOR_GROUPS, "Colors:Header][Inactive"):
            sections[group].update({"DecorationFocus": accent_rgb, "DecorationHover": accent_rgb})
        sections["Colors:Selection"].update(
            {
                "BackgroundNormal": accent_rgb,
                "BackgroundAlternate": math.to_kde(math.mix(accent, "#000000", 0.25)),
                "ForegroundNormal": math.to_kde(math.readable_foreground(accent)),
                "ForegroundActive": math.to_kde(math.readable_foreground(accent)),
            }
        )
        general = sections.setdefault("General", {})
        general["AccentColor"] = accent_rgb
        general["LastUsedCustomAccentColor"] = accent_rgb

    def render(self, sections: Sections) -> str:
        blocks = [f"[{section}]\n" + "".join(f"{key}={value}\n" for key, value in values.items()) for section, values in sections.items()]
        return "\n".join(blocks)
