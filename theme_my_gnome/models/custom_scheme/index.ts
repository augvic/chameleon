/** Everything a color scheme is made of, to go back to it. */
export interface SchemeValues {
    readonly background: string;
    readonly surface: string;
    readonly header: string;
    readonly text: string;
    readonly opacity: number;
    readonly blur: number;
}

/**
 * A color scheme the user designed once for both GTK and Qt. The accent color stays global. opacity is how much
 * of the windows' backgrounds is drawn, in percent (100 is opaque; text always stays solid), and blur how strongly
 * the desktop seen through them is blurred, from 0 to 100. original is what the scheme was when it was made (or the
 * scheme it was made from), which resetting goes back to; schemes saved before it was kept have none.
 */
export class CustomScheme {
    constructor(
        readonly name: string,
        readonly slug: string,
        readonly background: string,
        readonly surface: string,
        readonly header: string,
        readonly text: string,
        readonly opacity = 100,
        readonly blur = 0,
        readonly original: SchemeValues | null = null,
    ) {}

    get identifier(): string {
        return `custom:${this.slug}`;
    }

    /** The scheme's colors, opacity and blur, apart from its name. */
    get values(): SchemeValues {
        return { background: this.background, surface: this.surface, header: this.header, text: this.text, opacity: this.opacity, blur: this.blur };
    }

    get kdeName(): string {
        return `Custom-${this.slug}`;
    }

    get translucent(): boolean {
        return this.opacity < 100;
    }

    get alpha(): number {
        return this.opacity / 100;
    }

    equals(other: CustomScheme): boolean {
        return JSON.stringify(this) === JSON.stringify(other);
    }
}
