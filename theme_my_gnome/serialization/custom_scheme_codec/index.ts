import { ProfileFormatError } from '../../errors/index.js';
import { CustomScheme } from '../../models/index.js';
import type { SchemeValues } from '../../models/index.js';
import type { ColorMath } from '../../palette/index.js';

export const SCHEME_FORMAT = 'theme-my-gnome-color-scheme';
/** Schemes saved by Chameleon, the app this extension grew from: read as they are. */
const LEGACY_FORMAT = 'chameleon-color-scheme';
const FORMAT_VERSION = 1;
const COLOR_FIELDS = ['background', 'surface', 'header', 'text'] as const;
/** The least window opacity a scheme may ask for: below it text loses the background it needs to be read. */
export const MINIMUM_OPACITY = 40;

/** Custom color schemes as versioned, validated JSON. */
export class CustomSchemeCodec {
    constructor(private readonly colorMath: ColorMath) {}

    dumps(scheme: CustomScheme): string {
        const document = {
            format: SCHEME_FORMAT,
            version: FORMAT_VERSION,
            name: scheme.name,
            background: scheme.background,
            surface: scheme.surface,
            header: scheme.header,
            text: scheme.text,
            opacity: scheme.opacity,
            blur: scheme.blur,
            ...(scheme.original === null ? {} : { original: scheme.original }),
        };
        return `${JSON.stringify(document, null, 2)}\n`;
    }

    loads(text: string, slug: string): CustomScheme {
        let document: unknown;
        try {
            document = JSON.parse(text);
        } catch {
            throw new ProfileFormatError('The color scheme file is not valid JSON.');
        }
        if (typeof document !== 'object' || document === null || Array.isArray(document))
            throw new ProfileFormatError('This file is not a Theme My GNOME color scheme.');
        const data = document as Record<string, unknown>;
        if (data['format'] !== SCHEME_FORMAT && data['format'] !== LEGACY_FORMAT)
            throw new ProfileFormatError('This file is not a Theme My GNOME color scheme.');
        const name = data['name'];
        if (typeof name !== 'string' || !name.trim())
            throw new ProfileFormatError('The color scheme has no name.');
        const colors = COLOR_FIELDS.map(field => {
            const value = data[field];
            if (typeof value !== 'string' || !this.colorMath.isValid(value))
                throw new ProfileFormatError(`The color scheme's '${field}' color is missing or invalid.`);
            return this.colorMath.normalize(value);
        });
        // Schemes saved before windows could be translucent have neither: they stay opaque.
        const opacity = this.number(data['opacity'], 100, MINIMUM_OPACITY, 100);
        const blur = this.number(data['blur'], 0, 0, 100);
        return new CustomScheme(name.trim(), slug, colors[0]!, colors[1]!, colors[2]!, colors[3]!, opacity, blur, this.original(data['original']));
    }

    /** What the scheme was made as; a record that is damaged is left out, as if the scheme had none. */
    original(value: unknown): SchemeValues | null {
        if (typeof value !== 'object' || value === null || Array.isArray(value))
            return null;
        const data = value as Record<string, unknown>;
        const colors = COLOR_FIELDS.map(field => data[field]);
        if (!colors.every((color): color is string => typeof color === 'string' && this.colorMath.isValid(color)))
            return null;
        const [background, surface, header, text] = colors.map(color => this.colorMath.normalize(color)) as [string, string, string, string];
        return { background, surface, header, text, opacity: this.number(data['opacity'], 100, MINIMUM_OPACITY, 100), blur: this.number(data['blur'], 0, 0, 100) };
    }

    number(value: unknown, fallback: number, lowest: number, highest: number): number {
        if (typeof value !== 'number' || Number.isNaN(value))
            return fallback;
        return Math.max(lowest, Math.min(highest, Math.round(value)));
    }
}
