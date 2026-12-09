/**
 * A color scheme the user designed once for both GTK and Qt. The accent color stays global. opacity is how much
 * of the windows' backgrounds is drawn, in percent (100 is opaque; text always stays solid), and blur how strongly
 * the desktop seen through them is blurred, from 0 to 100.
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
    ) {}

    get identifier(): string {
        return `custom:${this.slug}`;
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
