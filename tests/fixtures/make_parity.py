"""Writes parity.json: what Chameleon (Python) computes, for Theme My GNOME's tests to compare against.

Run from the repository root while both live here: .venv/bin/python tests/fixtures/make_parity.py
"""

import json
from pathlib import Path

from chameleon.models import CustomScheme
from chameleon.palette import AccentStylesheet, ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer
from chameleon.palette.border_gradient import BorderGradient
from chameleon.serialization import AppearanceCodec

math = ColorMath()
gradient = BorderGradient()
colors = ["#3584e4", "#10202a", "#e6f2f5", "#ffffff", "#000000", "#c88800", "#808080", "#f4efe6", "#e66100", "#abc", "#7f3fbf"]
out: dict[str, object] = {
    "hls": {color: list(math.to_hls(color)) for color in colors},
    "from_hls": [[h, l, s, math.from_hls(h, l, s)] for h in (0, 0.1, 0.33, 0.5, 0.75, 0.99) for l in (0.1, 0.5, 0.8) for s in (0, 0.4, 1)],
    "mix": [[a, b, r, math.mix(a, b, r)] for a in colors[:5] for b in colors[5:8] for r in (0.08, 0.5)],
    "luminance": {color: math.luminance(color) for color in colors},
    "readable": {color: math.readable_foreground(color) for color in colors},
    "nearest": {color: math.nearest_gnome_accent(color) for color in colors},
    "kde": {color: math.to_kde(color) for color in colors},
}

parsed = {}
for text in ["rgba(33ccffee) rgba(00ff99ee) 45deg", "'rgba(595959aa)'", "#f00 0x80ff0000 -90deg", "rgba(255, 0, 0, 0.5)", "banana", "", "rgb(ff0000)"]:
    result = gradient.parse(text)
    parsed[text] = None if result is None else {"colors": result.colors, "angle": result.angle}
out["gradients"] = parsed
out["formats"] = [[cs, a, gradient.format(cs, a)] for cs, a in ((["#33ccff", "#00ff99ee"], 45), (["#595959"], 10), (["#ff0000", "#00ff00", "#0000ff"], 370))]

legacy = (
    '{"format": "chameleon-profile", "version": 1, "appearance": {"name": "Old", "themes": {"color_scheme": "prefer-dark", '
    '"qt_color_scheme": "Custom-ocean"}, "colors": {"accent": "#E66100"}, "fonts": {"window_title": {"family": "Inter", "size": 12}, '
    '"app_fonts": [{"application": "kitty", "font": {"family": "Fira Code", "size": 13}}]}, "wallpaper": {"lock_screen": "/a.png", '
    '"fit": "scaled"}, "window_borders": {"focused": ["#33CCFFFF", "#00ff9980"]}}}'
)
codec = AppearanceCodec(math)
out["legacy_profile"] = legacy
out["legacy_dump"] = json.loads(codec.dumps(codec.loads(legacy)))

builder = CustomSchemeBuilder(math)
schemes = {
    "paper": CustomScheme("Paper", "paper", "#f4efe6", "#fffaf2", "#e8dfd0", "#2b2620"),
    "glass": CustomScheme("Glass", "glass", "#10202a", "#162c38", "#0b1820", "#e6f2f5", opacity=80, blur=50),
    "contrast": CustomScheme("Contrast", "contrast", "#ffffff", "#f0f0f0", "#202020", "#101010", opacity=65, blur=0),
}
out["schemes"] = {
    slug: {
        "fields": [scheme.name, scheme.slug, scheme.background, scheme.surface, scheme.header, scheme.text, scheme.opacity, scheme.blur],
        "dark": builder.is_dark(scheme),
        "header_text": builder.header_text(scheme),
        "gtk3": builder.gtk3_rules(scheme),
        "gtk4": builder.gtk4_rules(scheme),
        "kde": builder.render_kde(builder.kde_sections(scheme)),
    }
    for slug, scheme in schemes.items()
}
accents = AccentStylesheet(math)
out["accents"] = {accent: {"gtk3": accents.gtk3_rules(accent), "gtk4": accents.gtk4_rules(accent)} for accent in ("#3584e4", "#F6D32D", "#2b2620")}
qt = QtPaletteBuilder(math)
out["qt_palettes"] = {f"{dark}:{accent}": qt.qt_ct_scheme(dark, accent) for dark in (False, True) for accent in ("#3584e4", "#e66100")}
svg = (
    '<svg><path style="fill:#3584e4"/><path fill="#1c71d8"/><path style="fill:#3584e4;stroke:#99c1f1"/>'
    '<path style="fill:#ffffff"/><path style="fill:#c0bfbc"/><stop style="stop-color:#62a0ea"/></svg>'
)
recolorer = SvgRecolorer(math)
out["svg"] = svg
out["recolored"] = {target: recolorer.recolor(svg, target) for target in ("#e66100", "#26a269", "#9141ac")}

# ── Catalogs, over a small fake system ──────────────────────────────────
import os
import struct

from chameleon.catalog import Catalog
from chameleon.configuration import Configuration
from chameleon.environment import Environment
from chameleon.palette import CustomSchemeBuilder as Builder
from chameleon.serialization import CustomSchemeCodec

system = Path(__file__).with_name("system")


def write(relative: str, text: str = "") -> None:
    path = system / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def xcursor(sizes: list[int]) -> bytes:
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(sizes))
    entries, images = b"", b""
    offset = 16 + 12 * len(sizes)
    for size in sizes:
        image = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1, size, size, 1, 2, 0) + b"\xff" * (size * size * 4)
        entries += struct.pack("<III", 0xFFFD0002, size, offset)
        images += image
        offset += len(image)
    return header + entries + images


share, home = "usr-share", "home"
for theme, folders in {"adw-gtk3": ("gtk-3.0", "gtk-4.0"), "adw-gtk3-dark": ("gtk-3.0", "gtk-4.0"), "Old": ("gtk-2.0",), "Arc-Dark": ("gtk-3.0",)}.items():
    for folder in folders:
        write(f"{share}/themes/{theme}/{folder}/gtk.css", "/* theme */")
write(f"{share}/themes/Emacs/gtk-3.0/gtk-keys.css", "/* keys */")
write(f"{share}/themes/Empty/README", "")
write(f"{home}/.themes/Mine/gtk-4.0/gtk.css", "/* mine */")
index = "[Icon Theme]\nName={name}\nInherits={inherits}\nDirectories=48x48/places,scalable/places\n\n[48x48/places]\nSize=48\n\n[scalable/places]\nSize=16\n"
for name, inherits in {"Papirus": "breeze,hicolor", "Papirus-Dark": "Papirus", "Papirus-Light": "Papirus", "breeze": "hicolor", "breeze-dark": "breeze", "Zafiro_light": "hicolor", "hicolor": ""}.items():
    write(f"{share}/icons/{name}/index.theme", index.format(name=name, inherits=inherits))
write(f"{share}/icons/breeze/48x48/places/folder.svg", "<svg/>")
write(f"{share}/icons/breeze/scalable/places/folder-documents.png", "png")
write(f"{share}/icons/Papirus/scalable/places/folder.svg", "<svg/>")
write(f"{home}/.local/share/icons/Chameleon-Folders/index.theme", "[Icon Theme]\nName=Chameleon-Folders\nX-Chameleon-Base=Papirus\nDirectories=48x48/places\n")
write(f"{share}/icons/default/index.theme", "[Icon Theme]\nInherits=Bibata\n")
cursor = system / share / "icons/Bibata/cursors/left_ptr"
cursor.parent.mkdir(parents=True, exist_ok=True)
cursor.write_bytes(xcursor([24, 32, 48]))
(system / share / "icons/Bibata/cursors/pointer").write_bytes(xcursor([24]))
write(f"{share}/icons/Bibata/index.theme", "[Icon Theme]\nName=Bibata\n")
write(f"{share}/icons/Folders/index.theme", (
    "[Icon Theme]\nName=Folders\nInherits=hicolor\nDirectories=48x48/places,48x48/apps,scalable/places\n\n"
    "[48x48/places]\nSize=48\nContext=Places\nType=Fixed\n\n[48x48/apps]\nSize=48\nContext=Applications\n\n"
    "[scalable/places]\nSize=64\nContext=Places\nType=Scalable\nMinSize=16\nMaxSize=256\n"
))
for icon in ("folder.svg", "folder-documents.svg", "user-home.svg", "folder-red.svg", "network-server.svg"):
    write(f"{share}/icons/Folders/48x48/places/{icon}", '<svg><path style="fill:#5294e2"/><path fill="#4877b1"/><path style="fill:#ffffff"/></svg>')
write(f"{share}/icons/Folders/48x48/apps/folder.svg", '<svg><path style="fill:#5294e2"/></svg>')
write(f"{share}/icons/Folders/scalable/places/folder-open.svg", '<svg><path style="fill:#3daee9;stroke:#1d99f3"/></svg>')
write(f"{share}/color-schemes/BreezeDark.colors", "[Colors:Window]\nBackgroundNormal=32,35,38\nForegroundNormal=252,252,252\n\n[Colors:View]\nBackgroundNormal=20,22,24\n\n[Colors:Header]\nBackgroundNormal=41,44,48\n")
write(f"{share}/color-schemes/BreezeLight.colors", "[Colors:Window]\nBackgroundNormal=239,240,241\nForegroundNormal=35,38,41\n")
write(f"{share}/color-schemes/KvNord.colors", "[Colors:Window]\nBackgroundNormal=46,52,64\nForegroundNormal=216,222,233\n# comment=1\n")
write(f"{share}/color-schemes/MidnightDark.colors", "[General]\nName=Broken\n")
write(f"{home}/.local/share/color-schemes/ChameleonBreezeDark-1a2b3c.colors", "[Colors:Window]\nBackgroundNormal=1,2,3\n")
write(f"{share}/Kvantum/KvNord/KvNord.kvconfig", "[%General]\n")
write(f"{share}/Kvantum/NotATheme/README", "")
write(f"{share}/Kvantum/KvGnome/KvGnome.kvconfig", "[%General]\n")
write(f"{share}/Kvantum/KvGnomeDark/KvGnomeDark.kvconfig", (
    "[%General]\nauthor=Someone\ncomposite=true\ntranslucent_windows=false\nreduce_window_opacity=0\nblurring=false\n\n"
    "[GeneralColors]\nwindow.color=#353535\nbase.color=#2d2d2d\nhighlight.color=#15539e\ntext.color=white\nwindow.text.color=white\n"
    "inactive.text.color=#ffffffc8\n\n[PanelButtonCommand]\ntext.normal.color=white\ntext.focus.color=#ffffff\nframe.element=button\n"
))
write(f"{share}/Kvantum/KvGnomeDark/KvGnomeDark.svg", (
    '<svg><defs><linearGradient id="g1"><stop style="stop-color:#1b1b1b;stop-opacity:0.5"/><stop style="stop-color:#15539e"/></linearGradient></defs>'
    '<path id="button-normal" style="fill:#2d2d2d;fill-rule:evenodd"/><path id="menu-normal" style="fill:#2d2d2d"/>'
    '<path id="lineedit-normal" style="fill:#1e1e1e;stroke:#ffffff" fill="#353535"/><path id="arrow-normal" style="fill:#ffffff"/>'
    '<path id="focus" style="fill:#15539e;opacity:0.8"/><text style="fill:#b74aff">x</text></svg>\n'
))
write(f"{share}/qt/styles/breeze6.so", "")
write(f"{share}/qt/platformthemes/libqt6ct.so", "")
write(f"{home}/.config/Kvantum/KvMine/KvMine.kvconfig", "[%General]\n")
glass = '{"format": "chameleon-color-scheme", "version": 1, "name": "Glass", "background": "#10202a", "surface": "#162c38", "header": "#0b1820", "text": "#e6f2f5", "opacity": 80, "blur": 50}'
for folder in ("chameleon", "theme-my-gnome"):
    write(f"{home}/.local/share/{folder}/schemes/glass.json", glass)
    write(f"{home}/.local/share/{folder}/schemes/broken.json", "{")
for image in ("gnome/adwaita-l.jpg", "gnome/adwaita-d.webp", "gnome/nested/deep/blobs.PNG", "gnome/notes.txt", "extra/a/b/c/d/too-deep.png"):
    write(f"{share}/backgrounds/{image}", "image")
link = system / share / "backgrounds/gnome/same.jpg"
if not link.is_symlink():
    os.symlink("adwaita-l.jpg", link)
write(f"{home}/.local/share/backgrounds/mine.png", "image")
for name, interfaces, use_in in (("gnome", "org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.Settings;org.freedesktop.impl.portal.Screenshot;", "gnome"),
                                 ("gtk", "org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.AppChooser;", "gnome;"),
                                 ("kde", "org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.Print;", "KDE"),
                                 ("hyprland", "org.freedesktop.impl.portal.FileChooser;org.freedesktop.impl.portal.ScreenCast;", "hyprland"),
                                 ("gnome-keyring", "org.freedesktop.impl.portal.Secret;org.freedesktop.impl.portal.Custom;", "gnome")):
    write(f"{share}/xdg-desktop-portal/portals/{name}.portal", f"[portal]\nDBusName=x\nInterfaces={interfaces}\nUseIn={use_in}\n")
write(f"{share}/xdg-desktop-portal/gnome-portals.conf", "[preferred]\ndefault=gnome;gtk;\n")

write(f"{share}/qt/libkvantum.so", "")
import chameleon.catalog.kvantum_themes as kvantum_module

# The same stand-in plugin the gjs tests use, so Kvantum counts as installed whatever the machine has.
kvantum_module.STYLE_PLUGINS = (system / share / "qt/libkvantum.so",)  # type: ignore[assignment]
import chameleon.catalog.qt_platform_themes as platform_module
import chameleon.catalog.qt_styles as styles_module

styles_module.HOST_STYLE_PLUGIN_DIRECTORIES = (system / share / "qt/styles",)  # type: ignore[assignment]
platform_module.PLUGIN_DIRECTORIES = (system / share / "qt/platformthemes",)  # type: ignore[assignment]
root = str(system)
configuration = Configuration({"HOME": f"{root}/{home}", "XDG_DATA_DIRS": f"{root}/{share}", "XDG_CURRENT_DESKTOP": "GNOME"})
catalog = Catalog(configuration, Environment(configuration), CustomSchemeCodec(math), math, Builder(math))


def relative(path: object) -> str:
    return str(path).removeprefix(root + "/") if str(path).startswith(root) else str(path)


def entry(theme: object) -> list[object]:
    return [theme.name, relative(theme.path), sorted(theme.capabilities)]  # type: ignore[attr-defined]


out["catalogs"] = {
    "gtk": [entry(theme) for theme in catalog.gtk_themes.available()],
    "icons_all": [entry(theme) for theme in catalog.icon_themes.all_entries()],
    "icons": [theme.name for theme in catalog.icon_themes.available()],
    "chain": catalog.icon_themes.inheritance_chain("Papirus-Dark"),
    "generated_base": catalog.icon_themes.generated_base("Chameleon-Folders"),
    "families": [[family.name, family.light, family.dark, list(family.members)] for family in catalog.icon_families.available()],
    "variants": [[name, dark, catalog.icon_families.variant(name, dark)] for name in ("Papirus", "Papirus-Light", "breeze", "Zafiro_light", "Missing") for dark in (False, True)],
    "lookup": {
        "folder": relative(catalog.icon_lookup.find("Papirus-Dark", ("folder",), 48)),
        "folder16": relative(catalog.icon_lookup.find("Papirus-Dark", ("folder",), 16)),
        "documents": relative(catalog.icon_lookup.find("Papirus", ("missing", "folder-documents"), 48)),
        "none": str(catalog.icon_lookup.find("Papirus", ("nothing",), 48)),
    },
    "kvantum": catalog.kvantum_themes.available(),
    "kvantum_find": relative(catalog.kvantum_themes.find("KvNord")),
    "kde": catalog.kde_color_schemes.available(),
    "kde_dark": {name: catalog.kde_color_schemes.is_dark(name) for name in ("BreezeDark", "BreezeLight", "KvNord", "MidnightDark")},
    "kde_read": catalog.kde_color_schemes.read("KvNord"),
    "custom": [[scheme.name, scheme.slug, scheme.opacity] for scheme in catalog.custom_schemes.available()],
    "slugs": {name: catalog.custom_schemes.slug_for(name) for name in ("My Scheme!", "  ", "Über Nord 2")},
    "schemes": [[s.identifier, s.name, s.kind, [s.colors.name, s.colors.slug, s.colors.background, s.colors.surface, s.colors.header, s.colors.text, s.colors.opacity, s.colors.blur], s.kde_name, s.dark] for s in catalog.color_schemes.available()],
    "find": {identifier: catalog.color_schemes.find(identifier).identifier for identifier in ("adwaita:dark", "custom:glass", "Custom-glass", "custom:gone", "BreezeDark", "GoneDark", "Gone")},
    "wallpapers": [relative(path) for path in catalog.wallpapers.available()],
    "portals": [[backend.name, list(backend.interfaces), list(backend.use_in)] for backend in catalog.portal_backends.available()],
    "portal_default": catalog.portal_backends.system_default(environment_desktop := Environment(configuration).desktop),
    "portal_interfaces": catalog.portal_backends.interfaces(),
    "cursors": [theme.name for theme in catalog.cursor_themes.available()],
    "cursor_sizes": catalog.cursor_themes.sizes("Bibata"),
    "cursor_previews": [[image.nominal_size, image.width, image.hotspot_x, image.hotspot_y, len(image.argb_pixels)] for image in catalog.cursor_themes.preview_images("Bibata", 30)],
}

# ── Synchronization ─────────────────────────────────────────────────────
from chameleon.models import Appearance
from chameleon.synchronization import Synchronization

synchronization = Synchronization(
    catalog.qt_styles, catalog.qt_platform_themes, catalog.kvantum_themes, catalog.color_schemes, Builder(math), catalog.icon_families, catalog.gtk_themes,
)
cases = []
for scheme, accent, icons in (("adwaita:light", "#3584e4", "Papirus"), ("adwaita:dark", "#E66100", "Papirus"), ("BreezeDark", "#3584e4", ""),
                              ("KvNord", "#9141ac", "breeze"), ("custom:glass", "#E66100", "Papirus-Light"), ("Gone", "#3584e4", "Missing")):
    appearance = Appearance()
    appearance.themes.color_scheme, appearance.colors.accent, appearance.icons.theme = scheme, accent, icons
    choices = synchronization.toolkits(appearance)
    cases.append({
        "scheme": scheme, "accent": accent, "icons": icons,
        "choices": {
            "gtk_theme": choices.gtk_theme, "gtk_dark": choices.gtk_dark, "desktop_color_scheme": choices.desktop_color_scheme, "qt_dark": choices.qt_dark,
            "qt_style": choices.qt_style, "qt_platform_theme": choices.qt_platform_theme, "kde_color_scheme": choices.kde_color_scheme,
            "kvantum_theme": choices.kvantum_theme.replace("Chameleon-Qt-", "ThemeMyGnome-Qt-"),
            "gtk_custom": choices.gtk_custom.slug if choices.gtk_custom else None, "color_scheme": choices.color_scheme,
            "palette": choices.palette.slug if choices.palette else None, "gtk_icon_theme": choices.gtk_icon_theme, "qt_icon_theme": choices.qt_icon_theme,
            "gtk_scheme_theme": choices.gtk_scheme_theme.replace("Chameleon-GTK-", "ThemeMyGnome-GTK-"), "gtk_scheme_base": choices.gtk_scheme_base,
            "live_gtk_theme": choices.live_gtk_theme.replace("Chameleon-GTK-", "ThemeMyGnome-GTK-"),
        },
    })
out["synchronization"] = cases

# ── Targets: GNOME settings and GTK, writing into a scratch home ────────
import dataclasses
import tempfile

from chameleon.backends import GnomeSettings, Gtk2, Gtk3, Gtk4, GtkSchemeTheme
from chameleon.environment import GSettings, IniEditor, ManagedBlock
from chameleon.formatting import FontFormatter
from chameleon.models import CommandResult

ALL_KEYS = {
    "org.gnome.desktop.interface": "gtk-theme icon-theme cursor-theme cursor-size font-name document-font-name monospace-font-name text-scaling-factor "
    "color-scheme accent-color font-antialiasing font-hinting font-rgba-order",
    "org.gnome.desktop.wm.preferences": "titlebar-font",
}


class Settings:
    """gsettings with every key these targets use, remembering what is written."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def exists(self, program: str) -> bool:
        return program == "gsettings"

    def run(self, arguments: list[str], extra_environment: object = None, timeout: object = None, input_text: object = None) -> CommandResult:
        if arguments[:2] == ["gsettings", "list-keys"]:
            return CommandResult(0, ALL_KEYS.get(arguments[2], ""), "")
        if arguments[:2] == ["gsettings", "get"]:
            return CommandResult(0, self.values.get(f"{arguments[2]}/{arguments[3]}", "''") + "\n", "")
        if arguments[:2] == ["gsettings", "set"]:
            self.values[f"{arguments[2]}/{arguments[3]}"] = arguments[4]
        return CommandResult(0, "", "")

    def spawn(self, arguments: list[str], extra_environment: object = None) -> None:
        return None


SEEDS = {
    ".gtkrc-2.0": 'gtk-theme-name="Foo"\n# keep me\ngtk-font-name="Sans 9"\n',
    ".config/gtk-3.0/settings.ini": "[Settings]\n# keep me\ngtk-theme-name=Old\nunknown-key=1\n",
    ".config/gtk-3.0/gtk.css": "@import url('mine.css');\n.user { color: red; }\n\n/* >>> chameleon >>> */\nold rules\n/* <<< chameleon <<< */\n",
    ".config/gtk-4.0/gtk.css": '@import url("first.css");\nwindow { padding: 1px; }\n',
}
out["target_seeds"] = SEEDS


def normalize(text: str) -> str:
    return (text.replace(root, "<system>").replace(">>> chameleon >>>", ">>> theme-my-gnome >>>").replace("<<< chameleon <<<", "<<< theme-my-gnome <<<")
            .replace("chameleon-scheme:", "theme-my-gnome-scheme:").replace("Chameleon-GTK-", "ThemeMyGnome-GTK-").replace(", by Chameleon", ", by Theme My GNOME"))


with tempfile.TemporaryDirectory() as scratch:
    for relative_path, text in SEEDS.items():
        seed = Path(scratch) / relative_path
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text(text, encoding="utf-8")
    target_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}"})
    settings = Settings()
    fonts, accent_rules, block = FontFormatter(), AccentStylesheet(math), ManagedBlock("chameleon")
    targets = [
        GtkSchemeTheme(target_configuration, catalog.gtk_themes, Builder(math), accent_rules),
        GnomeSettings(GSettings(settings), fonts, math),  # type: ignore[arg-type]
        Gtk2(target_configuration, catalog.gtk_themes, fonts),
        Gtk3(target_configuration, IniEditor(), block, fonts, accent_rules, Builder(math)),
        Gtk4(target_configuration, catalog.gtk_themes, IniEditor(), block, fonts, accent_rules, Builder(math), settings),  # type: ignore[arg-type]
    ]
    rounds = []
    for scheme, plain_gtk in (("adwaita:dark", False), ("custom:glass", False), ("BreezeDark", True)):
        appearance = Appearance()
        appearance.themes.color_scheme, appearance.colors.accent, appearance.icons.theme = scheme, "#e66100", "Papirus"
        appearance.cursors.theme, appearance.cursors.size = "Bibata", 32
        appearance.fonts.interface.size, appearance.fonts.scaling = 10.5, 1.25
        appearance.fonts.antialiasing, appearance.fonts.hinting = "rgba", "full"
        choices = synchronization.toolkits(appearance)
        if plain_gtk:
            choices = dataclasses.replace(choices, gtk_scheme_theme="", gtk_scheme_base="")
        for target_backend in targets:
            target_backend.apply(appearance, choices)
        files = {normalize(str(path.relative_to(scratch))): normalize(path.read_text(encoding="utf-8")) for path in sorted(Path(scratch).rglob("*")) if path.is_file()}
        recorded = {key: normalize(value) for key, value in sorted(settings.values.items())}
        rounds.append({"scheme": scheme, "plain_gtk": plain_gtk, "files": files, "settings": recorded})
    out["targets_gnome_gtk"] = rounds

# ── Targets: Qt and KDE ─────────────────────────────────────────────────
import re

from chameleon.backends import KdeApplications, KdeSchemeWriter, Kvantum, KvantumSchemeTheme, QtCt
from chameleon.palette import QtPaletteBuilder


class Bus(Settings):
    """Records the D-Bus signals and service restarts the KDE target asks for."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[list[str]] = []

    def run(self, arguments: list[str], extra_environment: object = None, timeout: object = None, input_text: object = None) -> CommandResult:
        if arguments[0] in ("gdbus", "systemctl"):
            self.calls.append(arguments)
        return super().run(arguments, extra_environment, timeout, input_text)


def normalize_qt(text: str) -> str:
    text = re.sub(r"\b(Chameleon|ThemeMyGnome)-[0-9a-f]{8}\b", "<generated-scheme>", normalize(text))
    return text.replace("X-Chameleon-Base", "X-Theme-My-Gnome-Base").replace("colors/Chameleon.conf", "colors/ThemeMyGnome.conf").replace(
        "Chameleon-Qt-", "ThemeMyGnome-Qt-").replace(", translucent, by Chameleon", ", translucent, by Theme My GNOME")


QT_SEEDS = {
    ".config/kdeglobals": "[General]\nfont=Old,9\nmyKey=1\n\n[KDE]\nAutomaticLookAndFeel=true\nSingleClick=false\n",
    ".config/qt6ct/qt6ct.conf": "[Appearance]\nstyle=Fusion\n\n[Interface]\nkeep=1\n",
    ".cache/icon-cache.kcache": "cache",
}
out["qt_seeds"] = QT_SEEDS
with tempfile.TemporaryDirectory() as scratch:
    for relative_path, text in QT_SEEDS.items():
        seed = Path(scratch) / relative_path
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text(text, encoding="utf-8")
    qt_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}"})
    bus = Bus()
    writer = KdeSchemeWriter(qt_configuration, catalog.kde_color_schemes, IniEditor(), math)
    qt_targets = [
        QtCt(5, qt_configuration, bus, IniEditor(), FontFormatter(), QtPaletteBuilder(math)),  # type: ignore[arg-type]
        QtCt(6, qt_configuration, bus, IniEditor(), FontFormatter(), QtPaletteBuilder(math)),  # type: ignore[arg-type]
        KvantumSchemeTheme(qt_configuration, catalog.kvantum_themes, Builder(math), math),
        Kvantum(qt_configuration, IniEditor()),
        KdeApplications(qt_configuration, IniEditor(), FontFormatter(), writer, bus),  # type: ignore[arg-type]
    ]
    qt_rounds = []
    for scheme, portal in (("KvNord", ""), ("custom:glass", ""), ("adwaita:light", "gnome")):
        appearance = Appearance()
        appearance.themes.color_scheme, appearance.colors.accent, appearance.icons.theme = scheme, "#3584e4", "Papirus"
        appearance.fonts.interface.size, appearance.fonts.antialiasing = 10.5, "none"
        appearance.portals.default = portal
        choices = synchronization.toolkits(appearance)
        bus.calls.clear()
        for target_backend in qt_targets:
            target_backend.apply(appearance, choices)
        files = {}
        for path in sorted(Path(scratch).rglob("*")):
            if not path.is_file():
                continue
            text = normalize_qt(path.read_text(encoding="utf-8").replace(scratch, "<home>"))
            name = normalize_qt(str(path.relative_to(scratch)))
            base_match = re.search(r"^X-Theme-My-Gnome-Base=(.*)$", text, re.M)
            if name.endswith("<generated-scheme>.colors") and base_match:
                name = name.replace("<generated-scheme>", f"<generated from {base_match.group(1)}>")
            files[name] = text
        qt_rounds.append({"scheme": scheme, "portal": portal, "files": files, "calls": len(bus.calls)})
    out["targets_qt_kde"] = qt_rounds

# ── Targets: fonts, cursors, session, portals, terminals, wallpaper, borders, Shell ──
from chameleon.backends import AppFonts, CursorFallback, Fontconfig, GnomeShellTheme, SessionEnvironment, TilingMyGnome, Wallpaper, XdgPortal
from chameleon.models import AppFont, FontSpec

ALL_KEYS["org.gnome.desktop.background"] = "picture-uri picture-uri-dark picture-options"
ALL_KEYS["org.gnome.desktop.screensaver"] = "picture-uri picture-options"


class Tiling:
    """Tiling My GNOME's settings, with the angle the user set."""

    def __init__(self) -> None:
        self.values = {"active-border": "'rgba(595959ff) rgba(00ff99ee) 120deg'"}

    def is_available(self) -> bool:
        return True

    def get(self, key: str, schema: str = "") -> str | None:
        return self.values.get(key)

    def get_string(self, key: str, schema: str = "") -> str | None:
        raw = self.get(key)
        return None if raw is None else raw.strip("'\"")

    def set_raw(self, key: str, value: str, schema: str = "") -> bool:
        self.values[key] = value
        return True

    def set_string(self, key: str, value: str, schema: str = "") -> bool:
        return self.set_raw(key, "'" + value + "'")


def normalize_more(text: str, scratch: str) -> str:
    return normalize(text.replace(scratch, "<home>")).replace("Generated by Chameleon.", "Generated by Theme My GNOME.").replace(
        "50-chameleon.conf", "50-theme-my-gnome.conf").replace("90-chameleon.conf", "90-theme-my-gnome.conf")


MORE_SEEDS = {
    ".config/kitty/kitty.conf": "include theme.conf\nfont_size 9\n",
    ".config/xdg-desktop-portal/gnome-portals.conf": "[preferred]\ndefault=gnome\n",
    ".config/fontconfig/conf.d/50-chameleon.conf": "<fontconfig/>\n",
    ".config/environment.d/90-chameleon.conf": "XCURSOR_THEME=Old\n",
}
out["more_seeds"] = MORE_SEEDS
with tempfile.TemporaryDirectory() as scratch:
    for relative_path, text in MORE_SEEDS.items():
        seed = Path(scratch) / relative_path
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text(text, encoding="utf-8")
    more_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}", "XDG_CURRENT_DESKTOP": "GNOME"})
    bus = Bus()
    tiling = Tiling()
    more_targets = [
        Fontconfig(more_configuration, bus, FontFormatter()),  # type: ignore[arg-type]
        CursorFallback(more_configuration, IniEditor()),
        SessionEnvironment(more_configuration, bus),  # type: ignore[arg-type]
        XdgPortal(more_configuration, Environment(more_configuration).desktop, bus, catalog.portal_backends),  # type: ignore[arg-type]
        AppFonts(more_configuration, ManagedBlock("chameleon"), FontFormatter()),
        Wallpaper(GSettings(bus)),  # type: ignore[arg-type]
        TilingMyGnome(tiling, gradient),  # type: ignore[arg-type]
    ]
    appearance = Appearance()
    appearance.themes.color_scheme = "adwaita:dark"
    appearance.fonts.interface = FontSpec("Inter & <Co>", 10.5)
    appearance.fonts.document = FontSpec("Noto Serif", 11)
    appearance.fonts.monospace = FontSpec("Fira Code", 12.5)
    appearance.fonts.hinting = "none"
    appearance.fonts.app_fonts = [AppFont("kitty", FontSpec("Fira Code", 13)), AppFont("foot", FontSpec("Iosevka", 11.5)),
                                  AppFont("ghostty", FontSpec("JetBrains Mono", 12)), AppFont("unknown", FontSpec("X", 9))]
    appearance.cursors.theme, appearance.cursors.size = "Bibata", 32
    appearance.wallpaper.desktop, appearance.wallpaper.fit = "/tmp/my pictures/beach.png", "scaled"
    appearance.window_borders.focused, appearance.window_borders.unfocused = ["#33ccff", "#00ff99ee"], ["#595959"]
    appearance.portals.default = "kde"
    appearance.portals.interfaces = {"org.freedesktop.impl.portal.FileChooser": "gnome", "org.freedesktop.impl.portal.Print": ""}
    choices = synchronization.toolkits(appearance)
    for target_backend in more_targets:
        target_backend.apply(appearance, choices)
    out["targets_more"] = {
        "files": {normalize_more(str(path.relative_to(scratch)), scratch): normalize_more(path.read_text(encoding="utf-8"), scratch)
                  for path in sorted(Path(scratch).rglob("*")) if path.is_file()},
        "settings": dict(sorted(bus.values.items())),
        "tiling": tiling.values,
        "environment": next(call[3:] for call in bus.calls if call[:3] == ["systemctl", "--user", "set-environment"]),
        "portal_restarted": any("xdg-desktop-portal.service" in call for call in bus.calls),
    }
shell_theme = GnomeShellTheme(Configuration({"HOME": "/nonexistent"}), None, None, math)  # type: ignore[arg-type]
out["shell_styles"] = {
    slug: shell_theme.stylesheet(scheme, builder.is_dark(scheme)).split("\n\n", 1)[1].replace(
        "placeholders that Chameleon fills", "placeholders that Theme My GNOME fills")
    for slug, scheme in schemes.items()
}

# ── Login screen: what is asked of the root helper ─────────────────────
from chameleon.backends import LoginScreen
from chameleon.environment import LoginScreenHelper
from chameleon.models import DisplayManager
from chameleon.preferences import Preferences

with tempfile.TemporaryDirectory() as scratch:
    login_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}", "CHAMELEON_SYSTEM_ROOT": scratch})
    gdm = DisplayManager("gdm", "GDM (GNOME)", "gnome-shell", False, "", supports_appearance=True, greeter_user="gdm")
    login = LoginScreen(login_configuration, gdm, LoginScreenHelper(Settings(), Path(scratch)), Preferences(login_configuration),  # type: ignore[arg-type]
                        catalog.icon_themes, math, FontFormatter(), Settings())  # type: ignore[arg-type]
    requests = []
    for scheme, accent, icons, cursor in (("adwaita:dark", "#e66100", "Papirus", "Bibata"), ("custom:glass", "#9141AC", "Chameleon-Folders", ""), ("BreezeLight", "#3584e4", "", "")):
        appearance = Appearance()
        appearance.themes.color_scheme, appearance.colors.accent, appearance.icons.theme, appearance.cursors.theme = scheme, accent, icons, cursor
        appearance.fonts.interface = FontSpec("NoSuchFamilyAnywhere", 10.5)
        requests.append({"scheme": scheme, "accent": accent, "icons": icons, "cursor": cursor, "arguments": login.request(appearance, synchronization.toolkits(appearance))})
    out["login_requests"] = requests

# ── Actions: folder colors, capturing the current look, custom schemes ──
from chameleon.actions.apply_appearance.folder_theme_builder import FolderThemeBuilder
from chameleon.actions.capture_appearance import CaptureAppearance
from chameleon.actions.save_custom_scheme import SaveCustomScheme
from chameleon.catalog import CustomSchemes
from chameleon.palette import SvgRecolorer
from chameleon.serialization import AppearanceCodec as Codec

with tempfile.TemporaryDirectory() as scratch:
    folder_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}"})
    folder_catalog = Catalog(folder_configuration, Environment(folder_configuration), CustomSchemeCodec(math), math, Builder(math))
    built = FolderThemeBuilder(folder_configuration, folder_catalog.icon_themes, SvgRecolorer(math), Settings()).build("Folders", "#e66100")  # type: ignore[arg-type]
    out["folder_theme"] = {
        "name": built.replace("Chameleon-Folders", "ThemeMyGnome-Folders"),
        "files": {str(path.relative_to(Path(scratch) / ".local/share/icons" / built)): path.read_text(encoding="utf-8").replace(
            "X-Chameleon-", "X-Theme-My-Gnome-").replace("recolored by Chameleon", "recolored by Theme My GNOME").replace("Chameleon-Folders", "ThemeMyGnome-Folders")
            for path in sorted((Path(scratch) / ".local/share/icons" / built).rglob("*")) if path.is_file()},
    }

CAPTURE_SEEDS = {
    ".config/gtk-3.0/settings.ini": "[Settings]\ngtk-theme-name=Adwaita-dark\ngtk-icon-theme-name=Old\ngtk-cursor-theme-size=40\ngtk-font-name=Inter Display 10.5\n",
    ".config/gtk-3.0/gtk.css": "/* >>> chameleon >>> */\n/* chameleon-scheme: custom:glass */\n@define-color accent_color #E66100;\n/* <<< chameleon <<< */\n",
    ".config/kdeglobals": "[General]\nColorScheme=Chameleon-12345678\n",
    ".local/share/color-schemes/Chameleon-12345678.colors": "[General]\nX-Chameleon-Base=KvNord\n",
    ".config/xdg-desktop-portal/portals.conf": "[preferred]\ndefault=gnome\norg.freedesktop.impl.portal.FileChooser=kde\nother=x\n",
}
CAPTURE_SETTINGS = {
    "org.gnome.desktop.interface/icon-theme": "'Chameleon-Folders-0123456789abcdef'",
    "org.gnome.desktop.interface/cursor-theme": "'Bibata'",
    "org.gnome.desktop.interface/cursor-size": "32",
    "org.gnome.desktop.interface/color-scheme": "'prefer-dark'",
    "org.gnome.desktop.interface/accent-color": "'teal'",
    "org.gnome.desktop.interface/font-name": "'Inter 11.5'",
    "org.gnome.desktop.interface/monospace-font-name": "'Fira Code 12'",
    "org.gnome.desktop.interface/text-scaling-factor": "1.25",
    "org.gnome.desktop.interface/font-antialiasing": "'rgba'",
    "org.gnome.desktop.interface/font-hinting": "'none'",
    "org.gnome.desktop.wm.preferences/titlebar-font": "'Cantarell Bold 11'",
    "org.gnome.desktop.background/picture-uri": "'file:///home/me/My%20Pictures/beach.png'",
    "org.gnome.desktop.background/picture-options": "'spanned'",
    "org.gnome.desktop.screensaver/picture-uri": "'file:///home/me/My%20Pictures/beach.png'",
    "org.gnome.shell.extensions.tiling-my-gnome/active-border": "'rgba(33ccffee) rgba(00ff99ee) 45deg'",
    "org.gnome.shell.extensions.tiling-my-gnome/inactive-border": "'rgba(595959aa)'",
}
out["capture_seeds"], out["capture_settings"] = CAPTURE_SEEDS, CAPTURE_SETTINGS
ALL_KEYS["org.gnome.shell.extensions.tiling-my-gnome"] = "active-border inactive-border"
with tempfile.TemporaryDirectory() as scratch:
    for relative_path, text in CAPTURE_SEEDS.items():
        seed = Path(scratch) / relative_path
        seed.parent.mkdir(parents=True, exist_ok=True)
        seed.write_text(text, encoding="utf-8")
    (Path(scratch) / ".local/share/icons/Chameleon-Folders-0123456789abcdef").mkdir(parents=True)
    (Path(scratch) / ".local/share/icons/Chameleon-Folders-0123456789abcdef/index.theme").write_text("[Icon Theme]\nX-Chameleon-Base=Papirus-Dark\nDirectories=48x48/places\n")
    capture_configuration = Configuration({"HOME": scratch, "XDG_DATA_DIRS": f"{root}/{share}"})
    capture_settings = Settings()
    capture_settings.values.update(CAPTURE_SETTINGS)
    capture_environment = Environment(capture_configuration, capture_settings)  # type: ignore[arg-type]
    capture_catalog = Catalog(capture_configuration, capture_environment, CustomSchemeCodec(math), math, Builder(math))
    captured = CaptureAppearance(capture_configuration, capture_environment, capture_catalog.icon_themes, capture_catalog.icon_families, FontFormatter(), math).execute()
    out["captured"] = json.loads(Codec(math).dumps(captured))["appearance"]

with tempfile.TemporaryDirectory() as scratch:
    scheme_configuration = Configuration({"HOME": scratch})
    saver = SaveCustomScheme(scheme_configuration, CustomSchemes(scheme_configuration, CustomSchemeCodec(math)), CustomSchemeCodec(math), Builder(math), math)
    first = saver.execute("My Glass!", "#10202A", "#162c38", "#0b1820", "#e6f2f5", opacity=75, blur=30)
    second = saver.execute("My Glass!", "#f4efe6", "#fffaf2", "#e8dfd0", "#2b2620")
    out["saved_schemes"] = {
        "slugs": [first.slug, second.slug],
        "files": {str(path.relative_to(scratch)).replace("/chameleon/", "/theme-my-gnome/"): path.read_text(encoding="utf-8").replace("chameleon-color-scheme", "theme-my-gnome-color-scheme")
                  for path in sorted(Path(scratch).rglob("*")) if path.is_file()},
    }

target = Path(__file__).with_name("parity.json")
target.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(f"Wrote {target}")
