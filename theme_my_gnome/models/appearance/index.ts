/** A font family and its size in points. */
export interface FontSpec {
    family: string;
    size: number;
}

/** A font a terminal keeps in its own configuration. */
export interface AppFont {
    application: string;
    font: FontSpec;
}

/**
 * One color scheme for the whole desktop: "adwaita:light" or "adwaita:dark", an installed KDE scheme's name
 * (Kvantum's included) or "custom:<slug>" for one the user designed.
 */
export interface ThemeSettings {
    colorScheme: string;
}

export interface ColorSettings {
    accent: string;
}

export interface IconSettings {
    theme: string;
}

export interface CursorSettings {
    theme: string;
    size: number;
}

export const ANTIALIASING = ['none', 'grayscale', 'rgba'] as const;
export const HINTING = ['none', 'slight', 'medium', 'full'] as const;
export type Antialiasing = (typeof ANTIALIASING)[number];
export type Hinting = (typeof HINTING)[number];

export interface FontSettings {
    interface: FontSpec;
    document: FontSpec;
    monospace: FontSpec;
    windowTitle: FontSpec;
    scaling: number;
    antialiasing: Antialiasing;
    hinting: Hinting;
    appFonts: AppFont[];
}

/** Which xdg-desktop-portal backend draws dialogs, overall ("" leaves GNOME's choice) and per interface. */
export interface PortalSettings {
    default: string;
    interfaces: Record<string, string>;
}

export const WALLPAPER_FITS = ['zoom', 'scaled', 'stretched', 'centered', 'wallpaper', 'spanned'] as const;
export type WallpaperFit = (typeof WALLPAPER_FITS)[number];

export interface WallpaperSettings {
    desktop: string;
    lockScreen: string;
    loginScreen: string;
    fit: WallpaperFit;
}

/** The corner radius sent to Tile My GNOME, plus its focused and unfocused border colors. */
export interface WindowBorderSettings {
    /** Window-corner radius in pixels, applied by Tile My GNOME with corner detection turned off. */
    radius: number;
    focused: string[];
    unfocused: string[];
}

/** Native GNOME app grid and dock preferences, saved with each profile. */
export interface ApplicationsSettings {
    alphabeticalMenu: boolean;
    dashToDock: boolean;
    dockPosition: 'left' | 'right' | 'bottom';
    dockAutoHide: boolean;
    dockIconSize: number;
    dockRadius: number;
    /** GNOME's overview opens as the session starts, as GNOME does; off, the desktop shows first. */
    startInOverview: boolean;
}

/** GNOME Shell's top bar: floating clear of the screen's edges, its corners, its height, and floating islands. */
export interface TopBarSettings {
    /** Held in from the screen's top and sides, rounded. */
    floating: boolean;
    /** Corner radius of the floating bar or of its islands, in pixels. */
    radius: number;
    /** Height in pixels; DEFAULT_TOP_BAR_HEIGHT keeps GNOME's own. */
    height: number;
    /** A background only behind each group of the bar: Activities, the clock, and the status icons. */
    islands: boolean;
}

export const DEFAULT_TOP_BAR_RADIUS = 12;
export const MAX_TOP_BAR_RADIUS = 32;
export const DEFAULT_TOP_BAR_HEIGHT = 32;
export const MIN_TOP_BAR_HEIGHT = 24;
export const MAX_TOP_BAR_HEIGHT = 64;

export const DEFAULT_WINDOW_RADIUS = 12;
export const MAX_WINDOW_RADIUS = 60;
export const DEFAULT_DOCK_RADIUS = 14;
export const MAX_DOCK_RADIUS = 40;

/** A whole look: what a profile holds and what applying it sets. */
export interface Appearance {
    name: string;
    themes: ThemeSettings;
    colors: ColorSettings;
    icons: IconSettings;
    cursors: CursorSettings;
    fonts: FontSettings;
    portals: PortalSettings;
    wallpaper: WallpaperSettings;
    windowBorders: WindowBorderSettings;
    applications: ApplicationsSettings;
    topBar: TopBarSettings;
}

/** Builds appearances: GNOME's own look as the starting point, and independent copies to edit. */
export class Appearances {
    create(): Appearance {
        return {
            name: 'Untitled',
            themes: { colorScheme: 'adwaita:light' },
            colors: { accent: '#3584e4' },
            icons: { theme: '' },
            cursors: { theme: '', size: 24 },
            fonts: {
                interface: { family: 'Cantarell', size: 11 },
                document: { family: 'Cantarell', size: 11 },
                monospace: { family: 'Monospace', size: 11 },
                windowTitle: { family: 'Cantarell', size: 11 },
                scaling: 1.0,
                antialiasing: 'grayscale',
                hinting: 'slight',
                appFonts: [],
            },
            portals: { default: '', interfaces: {} },
            wallpaper: { desktop: '', lockScreen: '', loginScreen: '', fit: 'zoom' },
            windowBorders: { radius: DEFAULT_WINDOW_RADIUS, focused: [], unfocused: [] },
            applications: {
                alphabeticalMenu: false, dashToDock: false, dockPosition: 'left', dockAutoHide: false,
                dockIconSize: 48, dockRadius: DEFAULT_DOCK_RADIUS, startInOverview: false,
            },
            topBar: { floating: false, radius: DEFAULT_TOP_BAR_RADIUS, height: DEFAULT_TOP_BAR_HEIGHT, islands: false },
        };
    }

    copy(appearance: Appearance): Appearance {
        return JSON.parse(JSON.stringify(appearance)) as Appearance;
    }

    equal(first: Appearance, second: Appearance): boolean {
        return JSON.stringify(first) === JSON.stringify(second);
    }
}
