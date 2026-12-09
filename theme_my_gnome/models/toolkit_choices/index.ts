import type { CustomScheme } from '../custom_scheme/index.js';

export interface ToolkitChoicesFields {
    readonly gtkTheme: string;
    readonly gtkDark: boolean;
    readonly desktopColorScheme: string;
    readonly qtDark: boolean;
    readonly qtStyle: string;
    readonly qtPlatformTheme: string;
    readonly kdeColorScheme: string;
    readonly kvantumTheme: string;
    readonly gtkCustom: CustomScheme | null;
    /** The scheme the profile names, and its four colors, for targets that dress the desktop itself in them. */
    readonly colorScheme: string;
    readonly palette: CustomScheme | null;
    /** The icon theme variant each toolkit uses: the light or dark one of the chosen family, to suit its scheme. */
    readonly gtkIconTheme: string;
    readonly qtIconTheme: string;
    /** A GTK theme generated for the scheme (adw-gtk3 with its colors), when adw-gtk3 is installed. */
    readonly gtkSchemeTheme: string;
    readonly gtkSchemeBase: string;
}

/** Everything decided on the user's behalf from the one color scheme chosen. */
export class ToolkitChoices implements ToolkitChoicesFields {
    readonly gtkTheme: string;
    readonly gtkDark: boolean;
    readonly desktopColorScheme: string;
    readonly qtDark: boolean;
    readonly qtStyle: string;
    readonly qtPlatformTheme: string;
    readonly kdeColorScheme: string;
    readonly kvantumTheme: string;
    readonly gtkCustom: CustomScheme | null;
    readonly colorScheme: string;
    readonly palette: CustomScheme | null;
    readonly gtkIconTheme: string;
    readonly qtIconTheme: string;
    readonly gtkSchemeTheme: string;
    readonly gtkSchemeBase: string;

    constructor(fields: ToolkitChoicesFields) {
        this.gtkTheme = fields.gtkTheme;
        this.gtkDark = fields.gtkDark;
        this.desktopColorScheme = fields.desktopColorScheme;
        this.qtDark = fields.qtDark;
        this.qtStyle = fields.qtStyle;
        this.qtPlatformTheme = fields.qtPlatformTheme;
        this.kdeColorScheme = fields.kdeColorScheme;
        this.kvantumTheme = fields.kvantumTheme;
        this.gtkCustom = fields.gtkCustom;
        this.colorScheme = fields.colorScheme;
        this.palette = fields.palette;
        this.gtkIconTheme = fields.gtkIconTheme;
        this.qtIconTheme = fields.qtIconTheme;
        this.gtkSchemeTheme = fields.gtkSchemeTheme;
        this.gtkSchemeBase = fields.gtkSchemeBase;
    }

    /**
     * The theme name for settings that open apps watch. GTK 3 apps only restyle live when the theme name changes;
     * the prefer-dark flag and gtk.css are read once, at start.
     */
    get liveGtkTheme(): string {
        if (this.gtkSchemeTheme)
            return this.gtkSchemeTheme;
        return this.gtkDark && this.gtkTheme === 'Adwaita' ? `${this.gtkTheme}-dark` : this.gtkTheme;
    }
}
