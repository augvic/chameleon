import type { FontSpec } from '../../models/index.js';

const HINT_STYLES: Readonly<Record<string, string>> = { none: 'hintnone', slight: 'hintslight', medium: 'hintmedium', full: 'hintfull' };

/** Fonts written the way each toolkit reads them: GTK's "Family 11", Qt 5 and Qt 6's QFont strings. */
export class FontFormatter {
    sizeText(size: number): string {
        return Number.isInteger(size) ? String(size) : String(Number.parseFloat(size.toPrecision(6)));
    }

    gtk(font: FontSpec): string {
        return `${font.family} ${this.sizeText(font.size)}`;
    }

    parseGtk(raw: string, fallback: FontSpec): FontSpec {
        const text = raw.trim().replace(/^['"]+|['"]+$/g, '');
        const space = text.lastIndexOf(' ');
        const family = space < 0 ? '' : text.slice(0, space);
        const size = Number(space < 0 ? text : text.slice(space + 1));
        if (!Number.isNaN(size) && (space < 0 ? text : text.slice(space + 1)).trim() !== '')
            return { family: family.trim() || fallback.family, size };
        return { family: text || fallback.family, size: fallback.size };
    }

    qt5(font: FontSpec): string {
        return `${font.family},${this.sizeText(font.size)},-1,5,50,0,0,0,0,0`;
    }

    qt6(font: FontSpec): string {
        return `${font.family},${this.sizeText(font.size)},-1,5,400,0,0,0,0,0,0,0,0,0,0,1`;
    }

    parseQt(raw: string, fallback: FontSpec): FontSpec {
        const parts = raw.trim().replace(/^"+|"+$/g, '').split(',');
        const size = Number(parts[1]);
        return parts.length > 1 && parts[1]!.trim() !== '' && !Number.isNaN(size) ? { family: parts[0]!, size } : fallback;
    }

    hintStyle(hinting: string): string {
        return HINT_STYLES[hinting] ?? 'hintslight';
    }

    xftRgba(antialiasing: string): string {
        return antialiasing === 'rgba' ? 'rgb' : 'none';
    }
}
