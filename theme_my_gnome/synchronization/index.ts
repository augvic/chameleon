import GLib from 'gi://GLib';

import type { ColorSchemes, GtkThemes, IconFamilies, KvantumThemes, QtPlatformThemes, QtStyles } from '../catalog/index.js';
import { ToolkitChoices } from '../models/index.js';
import type { Appearance, ColorSchemeEntry, CustomScheme } from '../models/index.js';
import type { CustomSchemeBuilder } from '../palette/index.js';

const GTK_THEME = 'Adwaita';
/** Kvantum's GNOME-like themes, the base of a translucent scheme's Qt theme. */
const TRANSLUCENT_BASES = { light: ['KvGnome'], dark: ['KvGnomeDark'] };
export const GTK_SCHEME_THEME_PREFIX = 'ThemeMyGnome-GTK-';
export const QT_SCHEME_THEME_PREFIX = 'ThemeMyGnome-Qt-';

/**
 * Decides everything the user is not asked about, so every toolkit ends up coherent with the one color scheme
 * chosen: the stock GTK theme in its light or dark form dressed in the scheme's colors, for Qt the scheme with the
 * style and platform theme it needs (Kvantum's own style for Kvantum's schemes, Breeze otherwise), and the light or
 * dark variant of the chosen icon theme, so icons always stand out from the background they are drawn on.
 */
export class Synchronization {
    constructor(
        private readonly qtStyles: QtStyles,
        private readonly qtPlatformThemes: QtPlatformThemes,
        private readonly kvantumThemes: KvantumThemes,
        private readonly colorSchemes: ColorSchemes,
        private readonly customSchemeBuilder: CustomSchemeBuilder,
        private readonly iconFamilies: IconFamilies,
        private readonly gtkThemes: GtkThemes,
    ) {}

    /**
     * One scheme dresses every toolkit: Qt gets its KDE scheme, GTK gets Adwaita in its light or dark form with the
     * scheme's colors laid over it, and its background decides what counts as dark everywhere else.
     */
    toolkits(appearance: Appearance): ToolkitChoices {
        const scheme = this.colorSchemes.find(appearance.themes.colorScheme);
        const kvantumTheme = this.translucentKvantumTheme(scheme, appearance.colors.accent) || this.kvantumTheme(scheme.kdeName);
        const icons = appearance.icons.theme;
        const iconVariant = icons ? this.iconFamilies.variant(icons, scheme.dark) : '';
        return new ToolkitChoices({
            gtkTheme: GTK_THEME,
            gtkDark: scheme.dark,
            desktopColorScheme: scheme.dark ? 'prefer-dark' : 'prefer-light',
            qtDark: scheme.dark,
            qtStyle: kvantumTheme ? 'kvantum' : this.qtStyles.preferred(),
            qtPlatformTheme: this.qtPlatformThemes.recommended(),
            kdeColorScheme: scheme.kdeName,
            kvantumTheme,
            gtkCustom: scheme.kind === 'adwaita' ? null : scheme.colors,
            colorScheme: scheme.identifier,
            palette: scheme.colors,
            gtkIconTheme: iconVariant,
            qtIconTheme: iconVariant,
            gtkSchemeTheme: this.gtkSchemeTheme(scheme.colors, scheme.dark, appearance.colors.accent),
            gtkSchemeBase: this.adwGtk3(scheme.dark),
        });
    }

    /**
     * adw-gtk3 draws GTK 3 (and plain GTK 4) apps with the named colors libadwaita uses, so unlike GTK's own
     * Adwaita it can wear any scheme. Used whenever it is installed.
     */
    adwGtk3(dark: boolean): string {
        const name = dark ? 'adw-gtk3-dark' : 'adw-gtk3';
        return this.gtkThemes.find(name)?.supports('gtk-3.0') ? name : '';
    }

    /** Named after what it shows: open GTK apps restyle only when the theme name changes. */
    gtkSchemeTheme(colors: CustomScheme, dark: boolean, accent: string): string {
        if (!this.adwGtk3(dark))
            return '';
        return GTK_SCHEME_THEME_PREFIX + this.digest([this.flag(dark), colors.background, colors.surface, colors.header, colors.text, accent.toLowerCase(), String(colors.opacity)]);
    }

    /**
     * The Kvantum theme written for a translucent custom scheme: only Kvantum's style draws Qt windows with
     * see-through backgrounds. Named after what it shows, as Qt apps read their theme once, when they start.
     */
    translucentKvantumTheme(scheme: ColorSchemeEntry, accent: string): string {
        const colors = scheme.colors;
        if (scheme.kind !== 'custom' || !colors.translucent || !this.kvantumThemes.styleInstalled())
            return '';
        const installed = this.kvantumThemes.available();
        if (!TRANSLUCENT_BASES[scheme.dark ? 'dark' : 'light'].some(base => installed.includes(base)))
            return '';
        return QT_SCHEME_THEME_PREFIX + this.digest([
            this.flag(scheme.dark), colors.background, colors.surface, colors.header, colors.text, accent.toLowerCase(), String(colors.opacity), String(colors.blur),
        ]);
    }

    /** The icon variant a custom scheme gets, for previews of a scheme still being edited. */
    customSchemeIconTheme(appearance: Appearance, scheme: CustomScheme): string {
        const icons = appearance.icons.theme;
        return icons ? this.iconFamilies.variant(icons, this.customSchemeBuilder.isDark(scheme)) : '';
    }

    kvantumTheme(scheme: string): string {
        if (!this.kvantumThemes.styleInstalled())
            return '';
        return this.kvantumThemes.available().includes(scheme) ? scheme : '';
    }

    /** The first ten hex digits of the SHA-256 of the parts, as Chameleon named the same themes. */
    digest(parts: readonly string[]): string {
        return (GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, parts.join('|'), -1) ?? '').slice(0, 10);
    }

    /** Booleans as Chameleon wrote them in these keys, so the same scheme gets the same name. */
    flag(value: boolean): string {
        return value ? 'True' : 'False';
    }
}
