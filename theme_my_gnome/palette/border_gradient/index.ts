const TOKEN = /rgba?\([^)]*\)|0x[0-9a-fA-F]{8}|#[0-9a-fA-F]{3,8}|-?\d+(?:\.\d+)?deg|\S+/g;
const PROFILE_COLOR = /^#([0-9a-f]{6}|[0-9a-f]{8})$/;
export const MAX_BORDER_COLORS = 10;
export const DEFAULT_ANGLE = 45;

/** Halves go to the even neighbour, as Chameleon rounded, so both read colors the same. */
function roundHalfEven(value: number): number {
    const floor = Math.floor(value);
    if (value - floor !== 0.5)
        return Math.round(value);
    return floor % 2 === 0 ? floor : floor + 1;
}

export interface Gradient {
    readonly colors: readonly string[];
    readonly angle: number;
}

/**
 * Translates between profile border colors (#rrggbb, or #rrggbbaa when translucent) and the gradient syntax Tiling
 * My Gnome stores, such as `rgba(33ccffee) rgba(00ff99ee) 45deg`.
 */
export class BorderGradient {
    isValid(color: string): boolean {
        return PROFILE_COLOR.test(color.trim().toLowerCase());
    }

    /** Opaque colors drop their alpha, so the common case reads like every other color in a profile. */
    normalize(color: string): string {
        const value = color.trim().toLowerCase();
        if (!this.isValid(value))
            throw new Error(`Invalid border color: ${color}`);
        return value.length === 9 && value.endsWith('ff') ? value.slice(0, 7) : value;
    }

    parse(text: string): Gradient | null {
        const colors: string[] = [];
        let angle = DEFAULT_ANGLE;
        for (const token of text.trim().replace(/^['"]|['"]$/g, '').match(TOKEN) ?? []) {
            if (token.endsWith('deg')) {
                angle = ((Math.round(Number.parseFloat(token)) % 360) + 360) % 360;
                continue;
            }
            const color = this.parseColor(token);
            if (color === null)
                return null;
            colors.push(color);
        }
        if (colors.length === 0 || colors.length > MAX_BORDER_COLORS)
            return null;
        return { colors, angle };
    }

    format(colors: readonly string[], angle: number): string {
        const channels = colors.slice(0, MAX_BORDER_COLORS).map(color => this.rgbaDigits(color));
        const joined = channels.map(digits => `rgba(${digits})`).join(' ');
        return channels.length > 1 ? `${joined} ${((angle % 360) + 360) % 360}deg` : joined;
    }

    rgbaDigits(color: string): string {
        const value = this.normalize(color).slice(1);
        return value.length === 8 ? value : `${value}ff`;
    }

    parseColor(token: string): string | null {
        const lower = token.toLowerCase();
        const functional = /^(rgba?)\((.*)\)$/.exec(lower);
        if (functional !== null) {
            const body = functional[2]!.trim();
            if (body.includes(','))
                return this.decimalColor(body);
            return this.hexColor(body, functional[1] === 'rgba' ? 8 : 6);
        }
        if (lower.startsWith('0x')) {
            const digits = lower.slice(2);
            return this.hexColor(digits.slice(2) + digits.slice(0, 2), 8);
        }
        if (lower.startsWith('#')) {
            let digits = lower.slice(1);
            if (digits.length === 3 || digits.length === 4)
                digits = [...digits].map(character => character + character).join('');
            return this.hexColor(digits, digits.length === 8 ? 8 : 6);
        }
        return null;
    }

    hexColor(digits: string, length: number): string | null {
        if (!new RegExp(`^[0-9a-f]{${length}}$`).test(digits))
            return null;
        return this.normalize(`#${digits}`);
    }

    decimalColor(body: string): string | null {
        const parts = body.split(',').map(part => Number(part.trim()));
        if (parts.some(part => Number.isNaN(part)) || parts.length < 3 || parts.length > 4)
            return null;
        const [red, green, blue] = parts.slice(0, 3).map(part => Math.max(0, Math.min(255, roundHalfEven(part))));
        const alpha = parts.length === 4 ? Math.max(0, Math.min(255, roundHalfEven(parts[3]! * 255))) : 255;
        const hex = (value: number): string => value.toString(16).padStart(2, '0');
        return this.normalize(`#${hex(red!)}${hex(green!)}${hex(blue!)}${hex(alpha)}`);
    }
}
