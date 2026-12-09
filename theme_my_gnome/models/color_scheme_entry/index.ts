import type { CustomScheme } from '../custom_scheme/index.js';

export type ColorSchemeKind = 'adwaita' | 'kde' | 'kvantum' | 'custom';

/**
 * One color scheme as the user picks it, for the whole desktop. Its four colors (in a CustomScheme) dress GTK
 * apps, its KDE scheme dresses Qt apps, and its background decides whether it counts as light or dark. kind is
 * GNOME's own light or dark, an installed KDE scheme, a KDE scheme that comes with a Kvantum theme, or one the user
 * designed.
 */
export class ColorSchemeEntry {
    constructor(
        readonly identifier: string,
        readonly name: string,
        readonly kind: ColorSchemeKind,
        readonly colors: CustomScheme,
        readonly kdeName: string,
        readonly dark: boolean,
    ) {}

    get isCustom(): boolean {
        return this.kind === 'custom';
    }
}
