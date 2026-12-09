/**
 * One icon theme as the user sees it, with the installed variant to use under a light and a dark color scheme.
 * Themes without variants are a family of one, whose light and dark variants are the theme itself.
 */
export class IconFamily {
    constructor(
        readonly name: string,
        readonly light: string,
        readonly dark: string,
        readonly members: readonly string[],
    ) {}

    variant(dark: boolean): string {
        return dark ? this.dark : this.light;
    }
}
