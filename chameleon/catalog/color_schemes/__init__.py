from ...models import ColorSchemeEntry, CustomScheme
from ...palette import ColorMath, CustomSchemeBuilder
from ..custom_schemes import CustomSchemes
from ..kde_color_schemes import KdeColorSchemes
from ..kvantum_themes import KvantumThemes

ADWAITA_PREFIX = "adwaita:"
# GNOME's own colors; Qt apps get the Breeze scheme closest to them.
ADWAITA: dict[bool, dict[str, str]] = {
    False: {"window": "#fafafb", "text": "#222226", "base": "#ffffff", "button": "#e8e8ea", "header": "#ebebed", "border": "#d0d0d4"},
    True: {"window": "#222226", "text": "#ffffff", "base": "#1d1d20", "button": "#3a3a3e", "header": "#2e2e32", "border": "#46464b"},
}
ADWAITA_QT = {False: "BreezeLight", True: "BreezeDark"}


class ColorSchemes:
    """Every color scheme the user can pick, in one list for the whole desktop: GNOME's Adwaita, every installed KDE
    scheme (Kvantum's included) and the user's own. Each one is read down to the four colors GTK apps are dressed
    in, so any of them works for GTK and Qt alike."""

    def __init__(
        self,
        kde_color_schemes: KdeColorSchemes,
        kvantum_themes: KvantumThemes,
        custom_schemes: CustomSchemes,
        color_math: ColorMath,
        custom_scheme_builder: CustomSchemeBuilder,
    ) -> None:
        self.kde_color_schemes = kde_color_schemes
        self.kvantum_themes = kvantum_themes
        self.custom_schemes = custom_schemes
        self.color_math = color_math
        self.custom_scheme_builder = custom_scheme_builder

    def available(self) -> list[ColorSchemeEntry]:
        custom = self.custom_schemes.available()
        custom_files = {scheme.kde_name for scheme in custom}
        kvantum = self.kvantum_names()
        installed = [self.kde_entry(name, kvantum) for name in self.kde_color_schemes.available() if name not in custom_files]
        return [self.adwaita(False), self.adwaita(True), *(self.custom_entry(scheme) for scheme in custom), *installed]

    def find(self, identifier: str) -> ColorSchemeEntry:
        """The scheme a profile names. A scheme that is no longer installed falls back on Adwaita, light or dark as
        its name suggests, so an old or shared profile still applies."""
        if identifier.startswith(ADWAITA_PREFIX):
            return self.adwaita(identifier == f"{ADWAITA_PREFIX}dark")
        if self.custom_schemes.is_custom(identifier):
            scheme = self.custom_schemes.find(identifier)
            if scheme is not None:
                return self.custom_entry(scheme)
        else:
            custom = self.custom_schemes.find_by_kde_name(identifier)
            if custom is not None:
                return self.custom_entry(custom)
            if self.kde_color_schemes.find(identifier) is not None:
                return self.kde_entry(identifier, self.kvantum_names())
        return self.adwaita("dark" in identifier.lower())

    def adwaita(self, dark: bool) -> ColorSchemeEntry:
        palette = ADWAITA[dark]
        name = f"Adwaita {'Dark' if dark else 'Light'}"
        slug = f"adwaita-{'dark' if dark else 'light'}"
        colors = CustomScheme(name, slug, palette["window"], palette["base"], palette["header"], palette["text"])
        return ColorSchemeEntry(f"{ADWAITA_PREFIX}{'dark' if dark else 'light'}", name, "adwaita", colors, ADWAITA_QT[dark], dark)

    def custom_entry(self, scheme: CustomScheme) -> ColorSchemeEntry:
        return ColorSchemeEntry(scheme.identifier, scheme.name, "custom", scheme, scheme.kde_name, self.custom_scheme_builder.is_dark(scheme))

    def kde_entry(self, name: str, kvantum: set[str]) -> ColorSchemeEntry:
        colors = self.kde_colors(name)
        return ColorSchemeEntry(name, name, "kvantum" if name in kvantum else "kde", colors, name, self.custom_scheme_builder.is_dark(colors))

    def kde_colors(self, name: str) -> CustomScheme:
        groups = self.kde_color_schemes.read(name)
        fallback = ADWAITA["dark" in name.lower()]

        def color(group: str, key: str, default: str) -> str:
            raw = groups.get(group, {}).get(key) or groups.get("Colors:Window", {}).get(key, "")
            channels = [channel.strip() for channel in raw.split(",")[:3]]
            if len(channels) == 3 and all(channel.isdigit() for channel in channels):
                return self.color_math.from_rgb((float(channels[0]), float(channels[1]), float(channels[2])))
            return default

        window = color("Colors:Window", "BackgroundNormal", fallback["window"])
        slug = "kde-" + self.custom_schemes.slug_for(name)
        return CustomScheme(
            name=name,
            slug=slug,
            background=window,
            surface=color("Colors:View", "BackgroundNormal", fallback["base"]),
            header=color("Colors:Header", "BackgroundNormal", window),
            text=color("Colors:Window", "ForegroundNormal", fallback["text"]),
        )

    def kvantum_names(self) -> set[str]:
        return set(self.kvantum_themes.available()) if self.kvantum_themes.style_installed() else set()
