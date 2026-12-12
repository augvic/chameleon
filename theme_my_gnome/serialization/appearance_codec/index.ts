import { ProfileFormatError } from '../../errors/index.js';
import { ANTIALIASING, Appearances, DEFAULT_DOCK_RADIUS, DEFAULT_WINDOW_RADIUS, HINTING, MAX_DOCK_RADIUS, MAX_TOP_BAR_HEIGHT, MAX_TOP_BAR_RADIUS, MAX_WINDOW_RADIUS, MIN_TOP_BAR_HEIGHT, WALLPAPER_FITS } from '../../models/index.js';
import type { AppFont, Appearance, FontSettings, FontSpec, ThemeSettings, TopBarSettings, WallpaperSettings, WindowBorderSettings } from '../../models/index.js';
import type { BorderGradient, ColorMath } from '../../palette/index.js';

export const PROFILE_FORMAT = 'theme-my-gnome-profile';
/** Profiles saved by Chameleon, the app this extension grew from: read as they are. */
const LEGACY_FORMAT = 'chameleon-profile';
const FORMAT_VERSION = 1;
type Mapping = Record<string, unknown>;

/**
 * Profiles as versioned, validated JSON. The file keeps the keys Chameleon used (snake_case), so profiles move
 * freely between the two; anything malformed is refused with a message that says what is wrong.
 */
export class AppearanceCodec {
    constructor(
        private readonly colorMath: ColorMath,
        private readonly borderGradient: BorderGradient,
        private readonly appearances: Appearances,
    ) {}

    dumps(appearance: Appearance): string {
        const fonts = appearance.fonts;
        const font = (spec: FontSpec) => ({ family: spec.family, size: spec.size });
        const document = {
            format: PROFILE_FORMAT,
            version: FORMAT_VERSION,
            appearance: {
                name: appearance.name,
                themes: { color_scheme: appearance.themes.colorScheme },
                colors: { accent: appearance.colors.accent },
                icons: { theme: appearance.icons.theme },
                cursors: { theme: appearance.cursors.theme, size: appearance.cursors.size },
                fonts: {
                    interface: font(fonts.interface),
                    document: font(fonts.document),
                    monospace: font(fonts.monospace),
                    window_title: font(fonts.windowTitle),
                    scaling: fonts.scaling,
                    antialiasing: fonts.antialiasing,
                    hinting: fonts.hinting,
                    app_fonts: fonts.appFonts.map(appFont => ({ application: appFont.application, font: font(appFont.font) })),
                },
                portals: { default: appearance.portals.default, interfaces: { ...appearance.portals.interfaces } },
                wallpaper: {
                    desktop: appearance.wallpaper.desktop,
                    lock_screen: appearance.wallpaper.lockScreen,
                    login_screen: appearance.wallpaper.loginScreen,
                    fit: appearance.wallpaper.fit,
                },
                window_borders: {
                    focused: [...appearance.windowBorders.focused],
                    unfocused: [...appearance.windowBorders.unfocused],
                    ...(appearance.windowBorders.radius === DEFAULT_WINDOW_RADIUS ? {} : { radius: appearance.windowBorders.radius }),
                },
                applications: {
                    alphabetical_menu: appearance.applications.alphabeticalMenu,
                    dash_to_dock: appearance.applications.dashToDock,
                    dock_position: appearance.applications.dockPosition,
                    dock_auto_hide: appearance.applications.dockAutoHide,
                    dock_icon_size: appearance.applications.dockIconSize,
                    ...(appearance.applications.dockRadius === DEFAULT_DOCK_RADIUS ? {} : { dock_radius: appearance.applications.dockRadius }),
                    ...(appearance.applications.startInOverview ? { start_in_overview: true } : {}),
                },
                ...(this.isDefaultTopBar(appearance.topBar) ? {} : {
                    top_bar: {
                        floating: appearance.topBar.floating,
                        radius: appearance.topBar.radius,
                        height: appearance.topBar.height,
                        islands: appearance.topBar.islands,
                    },
                }),
            },
        };
        return `${JSON.stringify(document, null, 2)}\n`;
    }

    loads(text: string): Appearance {
        let document: unknown;
        try {
            document = JSON.parse(text);
        } catch {
            throw new ProfileFormatError('The profile is not valid JSON.');
        }
        const root = this.mapping(document, 'profile');
        if (root['format'] !== PROFILE_FORMAT && root['format'] !== LEGACY_FORMAT)
            throw new ProfileFormatError('This file is not a Theme My GNOME profile.');
        const version = root['version'];
        if (typeof version !== 'number' || !Number.isInteger(version) || version > FORMAT_VERSION)
            throw new ProfileFormatError('This profile was made by a newer version of Theme My GNOME.');
        return this.appearance(this.mapping(root['appearance'], 'appearance'));
    }

    appearance(data: Mapping): Appearance {
        const defaults = this.appearances.create();
        return {
            name: this.text(data, 'name', defaults.name),
            themes: this.themes(this.section(data, 'themes')),
            colors: { accent: this.color(this.section(data, 'colors'), 'accent', defaults.colors.accent) },
            icons: { theme: this.text(this.section(data, 'icons'), 'theme', '') },
            cursors: { theme: this.text(this.section(data, 'cursors'), 'theme', ''), size: Math.trunc(this.number(this.section(data, 'cursors'), 'size', 24)) },
            fonts: this.fonts(this.section(data, 'fonts'), defaults.fonts),
            portals: this.portals(this.section(data, 'portals')),
            wallpaper: this.wallpaper(this.section(data, 'wallpaper')),
            windowBorders: this.windowBorders(this.section(data, 'window_borders')),
            applications: this.applications(this.section(data, 'applications'), defaults.applications),
            topBar: this.topBar(this.section(data, 'top_bar'), defaults.topBar),
        };
    }

    /** A top bar as GNOME draws it is left out of the profile. */
    isDefaultTopBar(topBar: TopBarSettings): boolean {
        const defaults = this.appearances.create().topBar;
        return topBar.floating === defaults.floating && topBar.radius === defaults.radius && topBar.height === defaults.height && topBar.islands === defaults.islands;
    }

    topBar(data: Mapping, fallback: TopBarSettings): TopBarSettings {
        const radius = this.number(data, 'radius', fallback.radius);
        if (!Number.isInteger(radius) || radius < 0 || radius > MAX_TOP_BAR_RADIUS)
            throw new ProfileFormatError(`top_bar.radius must be an integer from 0 to ${MAX_TOP_BAR_RADIUS}.`);
        const height = this.number(data, 'height', fallback.height);
        if (!Number.isInteger(height) || height < MIN_TOP_BAR_HEIGHT || height > MAX_TOP_BAR_HEIGHT)
            throw new ProfileFormatError(`top_bar.height must be an integer from ${MIN_TOP_BAR_HEIGHT} to ${MAX_TOP_BAR_HEIGHT}.`);
        return {
            floating: this.boolean(data, 'floating', fallback.floating),
            radius,
            height,
            islands: this.boolean(data, 'islands', fallback.islands),
        };
    }

    applications(data: Mapping, fallback: Appearance['applications']): Appearance['applications'] {
        return {
            alphabeticalMenu: this.boolean(data, 'alphabetical_menu', fallback.alphabeticalMenu),
            dashToDock: this.boolean(data, 'dash_to_dock', fallback.dashToDock),
            dockPosition: this.choice(data, 'dock_position', ['left', 'right', 'bottom'], fallback.dockPosition),
            dockAutoHide: this.boolean(data, 'dock_auto_hide', fallback.dockAutoHide),
            dockIconSize: this.dockIconSize(data, fallback.dockIconSize),
            dockRadius: this.dockRadius(data, fallback.dockRadius),
            startInOverview: this.boolean(data, 'start_in_overview', fallback.startInOverview),
        };
    }

    dockIconSize(data: Mapping, fallback: number): number {
        const value = this.number(data, 'dock_icon_size', fallback);
        if (!Number.isInteger(value) || value < 24 || value > 64)
            throw new ProfileFormatError("'dock_icon_size' must be an integer from 24 to 64.");
        return value;
    }

    dockRadius(data: Mapping, fallback: number): number {
        const value = this.number(data, 'dock_radius', fallback);
        if (!Number.isInteger(value) || value < 0 || value > MAX_DOCK_RADIUS)
            throw new ProfileFormatError(`'dock_radius' must be an integer from 0 to ${MAX_DOCK_RADIUS}.`);
        return value;
    }

    windowBorders(data: Mapping): WindowBorderSettings {
        const radius = this.number(data, 'radius', DEFAULT_WINDOW_RADIUS);
        if (!Number.isInteger(radius) || radius < 0 || radius > MAX_WINDOW_RADIUS)
            throw new ProfileFormatError(`window_borders.radius must be an integer from 0 to ${MAX_WINDOW_RADIUS}.`);
        return { radius, focused: this.borderColors(data, 'focused'), unfocused: this.borderColors(data, 'unfocused') };
    }

    borderColors(data: Mapping, key: string): string[] {
        const raw = data[key] ?? [];
        if (!Array.isArray(raw) || raw.length > 10)
            throw new ProfileFormatError(`window_borders.${key} must be a list of up to 10 colors.`);
        if (!raw.every(color => typeof color === 'string' && this.borderGradient.isValid(color)))
            throw new ProfileFormatError(`window_borders.${key} has a color that is not valid.`);
        return (raw as string[]).map(color => this.borderGradient.normalize(color));
    }

    themes(data: Mapping): ThemeSettings {
        const scheme = this.text(data, 'color_scheme', '');
        // The very first profiles used this key for GNOME's own setting.
        if (scheme && !['prefer-dark', 'prefer-light', 'default'].includes(scheme)) {
            if (!scheme.trim())
                throw new ProfileFormatError("'color_scheme' must name a color scheme.");
            return { colorScheme: scheme };
        }
        return { colorScheme: this.legacyScheme(data) };
    }

    /**
     * Profiles from before schemes were unified chose GTK and Qt apart. The most specific choice wins: a custom
     * GTK scheme, then a Qt scheme other than Breeze's plain light and dark, then GNOME's light or dark.
     */
    legacyScheme(data: Mapping): string {
        const legacyDark = this.text(data, 'color_scheme', '') === 'prefer-dark';
        const gtk = this.text(data, 'gtk_color_scheme', '');
        if (gtk.startsWith('custom:') && gtk.length > 'custom:'.length)
            return gtk;
        const qt = this.text(data, 'qt_color_scheme', '') || this.text(data, 'kde_color_scheme', '');
        if (qt.startsWith('Custom-'))
            return `custom:${qt.slice('Custom-'.length)}`;
        if (qt && !['BreezeLight', 'BreezeDark', 'light', 'dark'].includes(qt))
            return qt;
        const dark = legacyDark || gtk === 'dark' || (!gtk && ['BreezeDark', 'dark'].includes(qt));
        return dark ? 'adwaita:dark' : 'adwaita:light';
    }

    wallpaper(data: Mapping): WallpaperSettings {
        return {
            desktop: this.text(data, 'desktop', ''),
            lockScreen: this.text(data, 'lock_screen', ''),
            loginScreen: this.text(data, 'login_screen', ''),
            fit: this.choice(data, 'fit', WALLPAPER_FITS, 'zoom'),
        };
    }

    fonts(data: Mapping, defaults: FontSettings): FontSettings {
        const raw = data['app_fonts'] ?? [];
        if (!Array.isArray(raw))
            throw new ProfileFormatError('fonts.app_fonts must be a list.');
        return {
            interface: this.font(data, 'interface', defaults.interface),
            document: this.font(data, 'document', defaults.document),
            monospace: this.font(data, 'monospace', defaults.monospace),
            windowTitle: this.font(data, 'window_title', defaults.windowTitle),
            scaling: this.number(data, 'scaling', defaults.scaling),
            antialiasing: this.choice(data, 'antialiasing', ANTIALIASING, defaults.antialiasing),
            hinting: this.choice(data, 'hinting', HINTING, defaults.hinting),
            appFonts: raw.map(item => this.appFont(this.mapping(item, 'fonts.app_fonts[]'))),
        };
    }

    appFont(data: Mapping): AppFont {
        return { application: this.text(data, 'application', ''), font: this.font(data, 'font', { family: 'Monospace', size: 11 }) };
    }

    portals(data: Mapping): Appearance['portals'] {
        const interfaces = this.mapping(data['interfaces'] ?? {}, 'portals.interfaces');
        return {
            default: this.text(data, 'default', ''),
            interfaces: Object.fromEntries(Object.entries(interfaces).filter((entry): entry is [string, string] => typeof entry[1] === 'string')),
        };
    }

    font(data: Mapping, key: string, fallback: FontSpec): FontSpec {
        if (!(key in data))
            return { family: fallback.family, size: fallback.size };
        const raw = this.mapping(data[key], key);
        const size = this.number(raw, 'size', fallback.size);
        if (size < 1 || size > 200)
            throw new ProfileFormatError(`Font size for '${key}' is out of range.`);
        return { family: this.text(raw, 'family', fallback.family), size };
    }

    mapping(value: unknown, label: string): Mapping {
        if (typeof value !== 'object' || value === null || Array.isArray(value))
            throw new ProfileFormatError(`'${label}' must be an object.`);
        return value as Mapping;
    }

    section(data: Mapping, key: string): Mapping {
        return this.mapping(data[key] ?? {}, key);
    }

    text(data: Mapping, key: string, fallback: string): string {
        const value = data[key] ?? fallback;
        if (typeof value !== 'string')
            throw new ProfileFormatError(`'${key}' must be text.`);
        return value;
    }

    number(data: Mapping, key: string, fallback: number): number {
        const value = data[key] ?? fallback;
        if (typeof value !== 'number' || Number.isNaN(value))
            throw new ProfileFormatError(`'${key}' must be a number.`);
        return value;
    }

    boolean(data: Mapping, key: string, fallback: boolean): boolean {
        const value = data[key] ?? fallback;
        if (typeof value !== 'boolean')
            throw new ProfileFormatError(`'${key}' must be true or false.`);
        return value;
    }

    choice<Choice extends string>(data: Mapping, key: string, options: readonly Choice[], fallback: Choice): Choice {
        const value = this.text(data, key, fallback);
        if (!(options as readonly string[]).includes(value))
            throw new ProfileFormatError(`'${key}' must be one of: ${options.join(', ')}.`);
        return value as Choice;
    }

    color(data: Mapping, key: string, fallback: string): string {
        const value = this.text(data, key, fallback);
        if (!this.colorMath.isValid(value))
            throw new ProfileFormatError(`'${key}' is not a valid color.`);
        return this.colorMath.normalize(value);
    }
}
