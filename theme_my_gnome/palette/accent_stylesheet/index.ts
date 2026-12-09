import type { ColorMath } from '../color_math/index.js';

/** The GTK style rules that turn a theme's accent and selection colors into the chosen accent color. */
export class AccentStylesheet {
    constructor(private readonly colorMath: ColorMath) {}

    gtk3Rules(accentColor: string): string[] {
        const accent = this.colorMath.normalize(accentColor);
        const foreground = this.colorMath.readableForeground(accent);
        return [
            `@define-color theme_selected_bg_color ${accent};`,
            `@define-color theme_selected_fg_color ${foreground};`,
            `@define-color accent_color ${accent};`,
            `@define-color accent_bg_color ${accent};`,
            `@define-color accent_fg_color ${foreground};`,
        ];
    }

    gtk4Rules(accentColor: string): string[] {
        const accent = this.colorMath.normalize(accentColor);
        const foreground = this.colorMath.readableForeground(accent);
        return [
            `@define-color accent_color ${accent};`,
            `@define-color accent_bg_color ${accent};`,
            `@define-color accent_fg_color ${foreground};`,
            `@define-color theme_selected_bg_color ${accent};`,
            `:root { --accent-color: ${accent}; --accent-bg-color: ${accent}; --accent-fg-color: ${foreground}; }`,
        ];
    }
}
