import type { ColorMath } from '../color_math/index.js';

const COLOR_PATTERN = /#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g;
const MINIMUM_SATURATION = 0.12;
/** A fill or stroke color, as an attribute (fill="#2e3436") or in a style (fill:#2e3436). */
const GRAY_PAINT = /\b(fill|stroke)(=|:\s*)("?)(#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b)/g;

/** Moves the saturated colors of an icon onto a target hue, keeping relative light and shade. */
export class SvgRecolorer {
    constructor(private readonly colorMath: ColorMath) {}

    recolor(svg: string, target: string): string {
        const dominant = this.dominantColor(svg);
        if (dominant === null)
            return svg;
        const math = this.colorMath;
        const [targetHue, targetLightness, targetSaturation] = math.toHls(target);
        const [, dominantLightness, dominantSaturation] = math.toHls(dominant);
        return svg.replace(COLOR_PATTERN, color => {
            const [, lightness, saturation] = math.toHls(color);
            if (saturation < MINIMUM_SATURATION)
                return color;
            const newLightness = targetLightness + (lightness - dominantLightness);
            const newSaturation = targetSaturation * (dominantSaturation ? saturation / dominantSaturation : 1);
            return math.fromHls(targetHue, newLightness, newSaturation);
        });
    }

    /**
     * A symbolic icon KDE can recolor: its grays painted in "currentColor" under the class KDE's icon loader fills
     * with the scheme's text color (the "current-color-scheme" style Breeze and Papirus ship), its colored details
     * kept. The style keeps the icon's own gray for apps that do not recolor it; GTK paints symbolic icons itself.
     * Null when the icon already follows the color scheme or has no gray to recolor.
     */
    followingColorScheme(svg: string): string | null {
        if (svg.includes('current-color-scheme'))
            return null;
        const grays = new Map<string, number>();
        const recolored = svg.replace(GRAY_PAINT, (match, property: string, separator: string, quote: string, color: string) => {
            const normalized = this.colorMath.normalize(color);
            if (this.colorMath.toHls(normalized)[2] >= MINIMUM_SATURATION)
                return match;
            grays.set(normalized, (grays.get(normalized) ?? 0) + 1);
            return `${property}${separator}${quote}currentColor`;
        });
        const root = /<svg\b[^>]*>/.exec(recolored);
        if (grays.size === 0 || root === null || !recolored.includes('</svg>'))
            return null;
        const gray = [...grays.entries()].sort((a, b) => b[1] - a[1])[0]![0];
        const opening = root.index + root[0].length;
        const closing = recolored.lastIndexOf('</svg>');
        return `${recolored.slice(0, opening)}<style id="current-color-scheme" type="text/css">.ColorScheme-Text { color:${gray}; }</style>`
            + `<g class="ColorScheme-Text">${recolored.slice(opening, closing)}</g>${recolored.slice(closing)}`;
    }

    /** The most used saturated color; the first one met wins a tie. */
    dominantColor(svg: string): string | null {
        const counts = new Map<string, number>();
        for (const match of svg.matchAll(COLOR_PATTERN)) {
            const color = this.colorMath.normalize(match[0]);
            if (this.colorMath.toHls(color)[2] >= MINIMUM_SATURATION)
                counts.set(color, (counts.get(color) ?? 0) + 1);
        }
        let best: string | null = null;
        for (const [color, count] of counts)
            if (best === null || count > counts.get(best)!)
                best = color;
        return best;
    }
}
