import GLib from 'gi://GLib';

import type { ColorSchemes, GtkThemes, IconFamilies } from '../catalog/index.js';
import { ToolkitChoices } from '../models/index.js';
import type { Appearance, CustomScheme } from '../models/index.js';
import type { QtThemeBuilder } from '../environment/index.js';
import type { CustomSchemeBuilder } from '../palette/index.js';

const GTK_THEME = 'Adwaita';
/** Theme My GNOME's own Qt platform theme and style, from its Qt library. */
export const QT_PLATFORM_THEME = 'thememygnome';
export const QT_STYLE = 'ThemeMyGnome';
/** Qt's own style, for KDE apps' widgetStyle where the library cannot be built. */
const QT_FALLBACK_STYLE = 'Fusion';
export const GTK_SCHEME_THEME_PREFIX = 'ThemeMyGnome-GTK-';

/**
 * Decides everything the user is not asked about, so every toolkit ends up coherent with the one color scheme
 * chosen: the stock GTK theme in its light or dark form dressed in the scheme's colors, for Qt Theme My GNOME's own
 * platform theme and style, and the light or dark variant of the chosen icon theme, so icons always stand out from the background they are drawn on.
 */
export class Synchronization {
    constructor(
        private readonly colorSchemes: ColorSchemes,
        private readonly customSchemeBuilder: CustomSchemeBuilder,
        private readonly iconFamilies: IconFamilies,
        private readonly gtkThemes: GtkThemes,
        private readonly qtTheme: Pick<QtThemeBuilder, 'canBuild'>,
    ) {}

    /**
     * One scheme dresses every toolkit: Qt gets its KDE scheme, GTK gets Adwaita in its light or dark form with the
     * scheme's colors laid over it, and its background decides what counts as dark everywhere else.
     */
    toolkits(appearance: Appearance): ToolkitChoices {
        const scheme = this.colorSchemes.find(appearance.themes.colorScheme);
        const ownQt = this.qtTheme.canBuild();
        const icons = appearance.icons.theme;
        const iconVariant = icons ? this.iconFamilies.variant(icons, scheme.dark) : '';
        return new ToolkitChoices({
            gtkTheme: GTK_THEME,
            gtkDark: scheme.dark,
            desktopColorScheme: scheme.dark ? 'prefer-dark' : 'prefer-light',
            qtDark: scheme.dark,
            // Theme My GNOME's own Qt library; where it cannot be built, Qt is left as it is.
            qtStyle: ownQt ? QT_STYLE : QT_FALLBACK_STYLE,
            qtPlatformTheme: ownQt ? QT_PLATFORM_THEME : '',
            kdeColorScheme: scheme.kdeName,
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

    /** The icon variant a custom scheme gets, for previews of a scheme still being edited. */
    customSchemeIconTheme(appearance: Appearance, scheme: CustomScheme): string {
        const icons = appearance.icons.theme;
        return icons ? this.iconFamilies.variant(icons, this.customSchemeBuilder.isDark(scheme)) : '';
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
