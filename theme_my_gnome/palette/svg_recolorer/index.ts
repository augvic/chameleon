import type { ColorMath } from '../color_math/index.js';

const COLOR_PATTERN = /#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g;
const MINIMUM_SATURATION = 0.12;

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
