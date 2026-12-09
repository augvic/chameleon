const HEX_PATTERN = /^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;

/** GNOME's accent colors, by the name its accent-color setting takes. */
export const GNOME_ACCENTS: Readonly<Record<string, string>> = {
    blue: '#3584e4',
    teal: '#2190a4',
    green: '#3a944a',
    yellow: '#c88800',
    orange: '#ed5b00',
    red: '#e62d42',
    pink: '#d56199',
    purple: '#9141ac',
    slate: '#6f8396',
};

export type Rgb = readonly [number, number, number];
/** Hue, lightness and saturation, each from 0 to 1. */
export type Hls = readonly [number, number, number];

/** Color arithmetic on "#rrggbb" colors. */
export class ColorMath {
    isValid(value: string): boolean {
        return HEX_PATTERN.test(value.trim());
    }

    /** "#rrggbb" in lowercase; three-digit colors are expanded and an "aarrggbb" alpha is dropped. */
    normalize(value: string): string {
        const match = HEX_PATTERN.exec(value.trim());
        if (match === null)
            throw new Error(`Invalid color: ${value}`);
        let digits = match[1]!;
        if (digits.length === 3)
            digits = [...digits].map(character => character + character).join('');
        return `#${digits.slice(-6).toLowerCase()}`;
    }

    toRgb(value: string): Rgb {
        const digits = this.normalize(value).slice(1);
        return [Number.parseInt(digits.slice(0, 2), 16), Number.parseInt(digits.slice(2, 4), 16), Number.parseInt(digits.slice(4, 6), 16)];
    }

    fromRgb(rgb: readonly [number, number, number]): string {
        return `#${rgb.map(channel => Math.max(0, Math.min(255, this.round(channel))).toString(16).padStart(2, '0')).join('')}`;
    }

    /** Halves go to the even neighbour, as in the colors Chameleon generated, so both give the same files. */
    round(value: number): number {
        const floor = Math.floor(value);
        const fraction = value - floor;
        if (fraction !== 0.5)
            return Math.round(value);
        return floor % 2 === 0 ? floor : floor + 1;
    }

    toHls(value: string): Hls {
        const [red, green, blue] = this.toRgb(value).map(channel => channel / 255) as unknown as Rgb;
        const highest = Math.max(red, green, blue);
        const lowest = Math.min(red, green, blue);
        const lightness = (highest + lowest) / 2;
        if (highest === lowest)
            return [0, lightness, 0];
        const range = highest - lowest;
        const saturation = lightness <= 0.5 ? range / (highest + lowest) : range / (2 - highest - lowest);
        const redShare = (highest - red) / range;
        const greenShare = (highest - green) / range;
        const blueShare = (highest - blue) / range;
        let hue: number;
        if (red === highest)
            hue = blueShare - greenShare;
        else if (green === highest)
            hue = 2 + redShare - blueShare;
        else
            hue = 4 + greenShare - redShare;
        hue = (((hue / 6) % 1) + 1) % 1;
        return [hue, lightness, saturation];
    }

    fromHls(hue: number, lightness: number, saturation: number): string {
        const h = ((hue % 1) + 1) % 1;
        const l = this.clamp(lightness);
        const s = this.clamp(saturation);
        if (s === 0)
            return this.fromRgb([l * 255, l * 255, l * 255]);
        const upper = l <= 0.5 ? l * (1 + s) : l + s - l * s;
        const lower = 2 * l - upper;
        const channel = (offset: number): number => {
            const position = ((offset % 1) + 1) % 1;
            if (position < 1 / 6)
                return lower + (upper - lower) * position * 6;
            if (position < 0.5)
                return upper;
            if (position < 2 / 3)
                return lower + (upper - lower) * (2 / 3 - position) * 6;
            return lower;
        };
        return this.fromRgb([channel(h + 1 / 3) * 255, channel(h) * 255, channel(h - 1 / 3) * 255]);
    }

    mix(first: string, second: string, ratio: number): string {
        const a = this.toRgb(first);
        const b = this.toRgb(second);
        return this.fromRgb([0, 1, 2].map(index => a[index]! * (1 - ratio) + b[index]! * ratio) as unknown as Rgb);
    }

    /** Relative luminance, from 0 (black) to 1 (white). */
    luminance(value: string): number {
        const linear = (channel: number): number => {
            const scaled = channel / 255;
            return scaled <= 0.03928 ? scaled / 12.92 : ((scaled + 0.055) / 1.055) ** 2.4;
        };
        const [red, green, blue] = this.toRgb(value);
        return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue);
    }

    readableForeground(background: string): string {
        return this.luminance(background) > 0.35 ? '#000000' : '#ffffff';
    }

    /** The GNOME accent closest to a color, for settings that only take GNOME's named accents. */
    nearestGnomeAccent(value: string): string {
        const [hue, lightness, saturation] = this.toHls(value);
        if (saturation < 0.18)
            return 'slate';
        const distance = (candidate: string): number => {
            const [otherHue, otherLightness, otherSaturation] = this.toHls(candidate);
            const hueGap = Math.min(Math.abs(hue - otherHue), 1 - Math.abs(hue - otherHue));
            return hueGap * 4 + Math.abs(lightness - otherLightness) + Math.abs(saturation - otherSaturation) * 0.5;
        };
        return Object.keys(GNOME_ACCENTS).reduce((best, name) => (distance(GNOME_ACCENTS[name]!) < distance(GNOME_ACCENTS[best]!) ? name : best));
    }

    toKde(value: string): string {
        return this.toRgb(value).join(',');
    }

    toQtArgb(value: string): string {
        return `#ff${this.normalize(value).slice(1)}`;
    }

    clamp(value: number): number {
        return Math.max(0, Math.min(1, value));
    }
}
