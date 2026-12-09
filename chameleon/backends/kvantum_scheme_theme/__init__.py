import shutil
from pathlib import Path

from ...catalog import KvantumThemes
from ...configuration import Configuration
from ...models import Appearance, CustomScheme, ToolkitChoices
from ...palette import ColorMath, CustomSchemeBuilder
from .theme_painter import ThemePainter

PREFIX = "Chameleon-Qt-"
# Kvantum's GNOME-like themes, light and dark: the shapes Chameleon's translucent Qt theme is drawn with.
BASES = {False: "KvGnome", True: "KvGnomeDark"}
# Apps that draw video or 3D in their windows: kept opaque, as Kvantum's own translucent themes do.
OPAQUE_APPS = (
    "kaffeine,kmplayer,subtitlecomposer,kdenlive,vlc,smplayer,smplayer2,avidemux,avidemux2_qt4,avidemux3_qt4,avidemux3_qt5,"
    "kamoso,QtCreator,VirtualBox,VirtualBoxVM,trojita,dragon,digikam,lyx,mpv,haruna,krita,obs"
)
# How much of their own opacity widget backgrounds keep over the window's translucent background (fields, buttons,
# bars, lists and filled panels): enough to stand apart from it, little enough that the desktop still shows through.
LAYER = 0.4

WINDOW_TRANSLUCENT = {"interior": "true", "interior.element": "window", "frame.expansion": "0"}


class KvantumSchemeTheme:
    """Writes the Kvantum theme that makes Qt windows translucent in a custom color scheme. Only Kvantum's style can
    draw Qt windows with see-through backgrounds while their text stays solid, so a translucent scheme dresses Qt
    in a theme of its own: Kvantum's GNOME-like theme, light or dark, painted in the scheme's colors and accent, with
    its window backgrounds lowered to the scheme's opacity and blur asked of the compositor. Opaque schemes keep the
    usual Qt style and need none."""

    key = "kvantum_scheme_theme"
    label = "Kvantum translucent theme"
    description = "~/.config/Kvantum/Chameleon-Qt-*: a Kvantum theme in the color scheme's colors, for translucent Qt windows."

    def __init__(
        self, configuration: Configuration, kvantum_themes: KvantumThemes, custom_scheme_builder: CustomSchemeBuilder, color_math: ColorMath,
    ) -> None:
        self.themes = configuration.config_home / "Kvantum"
        self.kvantum_themes = kvantum_themes
        self.custom_scheme_builder = custom_scheme_builder
        self.color_math = color_math
        self.painter = ThemePainter(color_math)

    def is_available(self) -> bool:
        return True

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        name = toolkits.kvantum_theme
        if not name.startswith(PREFIX) or toolkits.palette is None:
            return
        base = self.kvantum_themes.find(BASES[toolkits.qt_dark])
        if base is None:
            return
        files = self.render(base, name, toolkits.palette, appearance.colors.accent)
        target = self.themes / name
        for file_name, text in files.items():
            path = target / file_name
            if not path.is_file() or path.read_text(encoding="utf-8", errors="replace") != text:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        self.remove_old_themes(keep=name)

    def render(self, base: Path, name: str, scheme: CustomScheme, accent: str) -> dict[str, str]:
        kvconfig = (base / f"{base.name}.kvconfig").read_text(encoding="utf-8", errors="replace")
        colors = self.sections(kvconfig).get("GeneralColors", {})
        base_colors = (
            self.resolve(colors.get("window.color", "#ffffff")), self.resolve(colors.get("window.text.color", "#000000")), self.resolve(colors.get("highlight.color", "#3584e4")),
        )
        scheme_colors = (scheme.background, scheme.text, self.color_math.normalize(accent))
        svg = base / f"{base.name}.svg"
        files = {f"{name}.kvconfig": self.kvconfig(kvconfig, base_colors, scheme_colors, scheme, accent)}
        if svg.is_file():
            painted = self.painter.paint_svg(svg.read_text(encoding="utf-8", errors="replace"), base_colors, scheme_colors, LAYER)
            files[f"{name}.svg"] = self.with_window(painted, scheme)
        return files

    def with_window(self, svg: str, scheme: CustomScheme) -> str:
        """The window's background, at the scheme's opacity: Kvantum draws translucent windows with this element
        (named in [WindowTranslucent]) rather than the palette, so the palette's window color can stay a light layer
        for the panels that fill themselves with it."""
        window = f'<rect id="window-normal" x="-1000" y="-1000" width="32" height="32" style="fill:{scheme.background};fill-opacity:{scheme.alpha:.2f}"/>'
        closing = svg.rfind("</svg>")
        return svg[:closing] + window + "\n" + svg[closing:] if closing >= 0 else svg

    def kvconfig(self, text: str, base: tuple[str, str, str], painted: tuple[str, str, str], scheme: CustomScheme, accent: str) -> str:
        overrides = {
            "%General": self.general(scheme), "GeneralColors": self.general_colors(scheme, accent), "Hacks": self.hacks(scheme), "WindowTranslucent": WINDOW_TRANSLUCENT,
        }
        if "[WindowTranslucent]" not in text:
            text = text.rstrip("\n") + "\n\n[WindowTranslucent]\n"
        if "[Hacks]" not in text:
            text = text.rstrip("\n") + "\n\n[Hacks]\n"
        lines: list[str] = []
        section = ""
        pending: dict[str, str] = {}

        def close_section() -> None:
            """Keys the base theme lacks go at the end of their section, before the blank lines that close it."""
            blanks = 0
            while lines and not lines[-1].strip():
                lines.pop()
                blanks += 1
            lines.extend(f"{key}={value}" for key, value in pending.items())
            lines.extend([""] * blanks)

        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                close_section()
                section = stripped[1:-1]
                pending = dict(overrides.get(section, {}))
                lines.append(line)
                continue
            key, separator, value = line.partition("=")
            key = key.strip()
            if separator and key in pending:
                lines.append(f"{key}={pending.pop(key)}")
            elif separator and "color" in key:
                lines.append(f"{key}={self.painter.paint(value.strip(), base, painted)}")
            else:
                lines.append(line)
        close_section()
        return "\n".join(lines) + "\n"

    def general(self, scheme: CustomScheme) -> dict[str, str]:
        blurred = "true" if scheme.blur > 0 else "false"
        return {
            "comment": f"{scheme.name}, translucent, by Chameleon",
            "composite": "true",
            "translucent_windows": "true",
            # The window's own element carries the opacity (see with_window); lowering it again would double it.
            "reduce_window_opacity": "0",
            "blurring": blurred,
            "popup_blurring": blurred,
            "opaque": OPAQUE_APPS,
        }

    def hacks(self, scheme: CustomScheme) -> dict[str, str]:
        """Views some apps paint themselves, made see-through as Kvantum's own translucent themes do."""
        return {
            "blur_translucent": "true" if scheme.blur > 0 else "false",
            "transparent_dolphin_view": "true",
            "transparent_ktitle_label": "true",
            "transparent_pcmanfm_sidepane": "true",
            "transparent_pcmanfm_view": "true",
        }

    def general_colors(self, scheme: CustomScheme, accent: str) -> dict[str, str]:
        builder, math = self.custom_scheme_builder, self.color_math
        accent = math.normalize(accent)
        muted = builder.muted_text(scheme)
        # Panels, lists and views fill themselves with these, over the window's background: a light layer of them.
        layer = f"{round(LAYER * 255):02x}"
        alternate = math.mix(scheme.surface, scheme.text, 0.04)
        return {
            "window.color": scheme.background + layer,
            "inactive.window.color": scheme.background + layer,
            "base.color": scheme.surface + layer,
            "inactive.base.color": scheme.surface + layer,
            "alt.base.color": alternate + layer,
            "inactive.alt.base.color": alternate + layer,
            "button.color": builder.button(scheme),
            "highlight.color": accent,
            "inactive.highlight.color": accent,
            "text.color": scheme.text,
            "inactive.text.color": scheme.text,
            "window.text.color": scheme.text,
            "inactive.window.text.color": muted,
            "button.text.color": scheme.text,
            "disabled.text.color": muted,
            "highlight.text.color": math.readable_foreground(accent),
            "progress.indicator.text.color": math.readable_foreground(accent),
        }

    def sections(self, text: str) -> dict[str, dict[str, str]]:
        sections: dict[str, dict[str, str]] = {}
        current: dict[str, str] = {}
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                current = sections.setdefault(stripped[1:-1], {})
            elif "=" in stripped:
                key, _, value = stripped.partition("=")
                current[key.strip()] = value.strip()
        return sections

    def resolve(self, value: str) -> str:
        value = {"white": "#ffffff", "black": "#000000"}.get(value.lower(), value)
        return self.color_math.normalize(value[:7]) if self.color_math.is_valid(value[:7]) else "#808080"

    def remove_old_themes(self, keep: str) -> None:
        if not self.themes.is_dir():
            return
        for folder in self.themes.iterdir():
            if folder.name.startswith(PREFIX) and folder.name != keep:
                shutil.rmtree(folder, ignore_errors=True)
