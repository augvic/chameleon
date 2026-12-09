import type { ColorMath } from '../../../palette/index.js';

/** (window background, text, highlight) of a base theme or of a scheme. */
export type Trio = readonly [string, string, string];

// Hex colors, with Kvantum's optional alpha byte, and the two color names Kvantum's own themes use.
const COLOR = /#(?<hex>[0-9a-fA-F]{6})(?<alpha>[0-9a-fA-F]{2})?\b|\b(?<name>white|black)\b/g;
const NAMED: Readonly<Record<string, string>> = { white: '#ffffff', black: '#000000' };
// Colors at least this saturated are the theme's highlight (selections, focus); the rest are its greys.
const SATURATED = 0.25;
// A grey this close to the base theme's background, or beyond it away from the text, fills a widget's background.
const BACKGROUND_PLACE = 0.35;
const NEUTRAL_CHROMA = 0.12;
const TAG = /<[^<>]+>/g;
const STYLE = /style="([^"]*)"/g;
const IDENTIFIER = /\bid="([^"]*)"/;
// Elements drawn over other content, kept solid as their text needs a background of its own: menus and tooltips.
const SOLID_ELEMENTS = /^(menu($|-|item)|tooltip)/;

/**
 * Moves a Kvantum theme's colors onto a color scheme, in its SVG and its kvconfig alike. Each grey keeps where it
 * stood between the base theme's window background and its text, so frames, grooves and sunken fields keep their
 * contrast in the scheme's own tones; saturated colors take the accent's hue, with their light and shade.
 */
export class ThemePainter {
    constructor(private readonly colorMath: ColorMath) {}

    paint(text: string, base: Trio, scheme: Trio): string {
        const cache = new Map<string, string>();
        return text.replace(COLOR, (...match) => {
            const groups = match[match.length - 1] as { hex?: string; alpha?: string; name?: string };
            const original = (groups.name ? NAMED[groups.name]! : `#${groups.hex}`).toLowerCase();
            if (!cache.has(original))
                cache.set(original, this.color(original, base, scheme));
            return cache.get(original)! + (groups.alpha ?? '');
        });
    }

    /**
     * Paints the SVG, and lets widget backgrounds (buttons, fields, bars) show what is behind them: their fills
     * (plain or gradient) keep only `layer` of their opacity, over the window's own translucent background. Menus
     * and tooltips stay solid. layer 1.0 changes no opacity.
     */
    paintSvg(svg: string, base: Trio, scheme: Trio, layer: number): string {
        let output = '';
        let last = 0;
        for (const match of svg.matchAll(TAG)) {
            output += this.paint(svg.slice(last, match.index), base, scheme) + this.tag(match[0], base, scheme, layer);
            last = match.index! + match[0].length;
        }
        return output + this.paint(svg.slice(last), base, scheme);
    }

    tag(text: string, base: Trio, scheme: Trio, layer: number): string {
        const identifier = IDENTIFIER.exec(text);
        const solid = layer >= 1 || (identifier !== null && SOLID_ELEMENTS.test(identifier[1]!));
        let output = '';
        let last = 0;
        for (const match of text.matchAll(STYLE)) {
            const declarations = solid ? this.paint(match[1]!, base, scheme) : this.style(match[1]!, base, scheme, layer);
            output += `${this.paint(text.slice(last, match.index), base, scheme)}style="${declarations}"`;
            last = match.index! + match[0].length;
        }
        return output + this.paint(text.slice(last), base, scheme);
    }

    style(declarations: string, base: Trio, scheme: Trio, layer: number): string {
        const properties = new Map<string, string>();
        for (const declaration of declarations.split(';')) {
            const separator = declaration.indexOf(':');
            if (separator >= 0)
                properties.set(declaration.slice(0, separator).trim(), declaration.slice(separator + 1).trim());
        }
        for (const [colorKey, opacityKey] of [['fill', 'fill-opacity'], ['stop-color', 'stop-opacity']] as const) {
            const original = properties.get(colorKey) ?? '';
            if (/^#[0-9a-fA-F]{6}$/.test(original) && this.isBackground(original.toLowerCase(), base)) {
                const opacity = Number(properties.get(opacityKey) ?? '1');
                properties.set(opacityKey, ((Number.isNaN(opacity) ? 1 : opacity) * layer).toFixed(3));
            }
        }
        return [...properties].map(([name, value]) => `${name}:${this.paint(value, base, scheme)}`).join(';');
    }

    isBackground(color: string, base: Trio): boolean {
        const math = this.colorMath;
        const [red, green, blue] = math.toRgb(color);
        if ((Math.max(red, green, blue) - Math.min(red, green, blue)) / 255 >= NEUTRAL_CHROMA)
            return false;
        const baseBackground = math.toHls(base[0])[1];
        const span = math.toHls(base[1])[1] - baseBackground;
        const place = Math.abs(span) > 0.05 ? (math.toHls(color)[1] - baseBackground) / span : 0;
        return place <= BACKGROUND_PLACE;
    }

    color(color: string, base: Trio, scheme: Trio): string {
        const math = this.colorMath;
        const [, lightness, saturation] = math.toHls(color);
        if (saturation >= SATURATED) {
            const [, baseLightness, baseSaturation] = math.toHls(base[2]);
            const [targetHue, targetLightness, targetSaturation] = math.toHls(scheme[2]);
            const newSaturation = targetSaturation * (baseSaturation ? saturation / baseSaturation : 1);
            return math.fromHls(targetHue, math.clamp(targetLightness + lightness - baseLightness), math.clamp(newSaturation));
        }
        const baseBackground = math.toHls(base[0])[1];
        const span = math.toHls(base[1])[1] - baseBackground;
        const place = Math.abs(span) > 0.05 ? (lightness - baseBackground) / span : 0;
        if (place >= 0 && place <= 1)
            return math.mix(scheme[0], scheme[1], place);
        // Beyond the background, away from the text (sunken fields, shadows): the background, moved as far.
        const [schemeHue, schemeLightness, schemeSaturation] = math.toHls(scheme[0]);
        const schemeSpan = math.toHls(scheme[1])[1] - schemeLightness;
        const direction = (schemeSpan >= 0) === (span >= 0) ? 1 : -1;
        return math.fromHls(schemeHue, math.clamp(schemeLightness + (lightness - baseBackground) * direction), schemeSaturation);
    }
}
