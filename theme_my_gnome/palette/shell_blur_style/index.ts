import type { CustomScheme } from '../../models/index.js';
import type { ColorMath } from '../color_math/index.js';

/** How the Shell blurs what is behind its surfaces and the windows, from the color scheme. */
export interface BlurLook {
    /** The scheme's background, laid over the blur so text stays readable whatever the wallpaper. */
    readonly background: string;
    /** The scheme's blur, from 1 to 100. */
    readonly blur: number;
    /** How much of the tint is drawn over the blur, from 0 to 1. */
    readonly tint: number;
    /** Whether app windows are translucent, so the desktop behind them is blurred too. */
    readonly windows: boolean;
}

/** The Shell's blur radius at the scheme's strongest blur, in pixels. */
const STRONGEST_RADIUS = 120;
/** The tint stays strong enough for the panel's and menus' text, and light enough to show the blur. */
const MINIMUM_TINT = 0.6;
const MAXIMUM_TINT = 0.85;

/**
 * The blur Theme My GNOME draws itself, in place of Blur my Shell: behind the top bar, menus and the dock, each tinted
 * with the scheme's background, and behind app windows while the scheme makes them translucent. A scheme without blur
 * leaves the Shell as GNOME draws it.
 */
export class ShellBlurStyle {
    constructor(private readonly colorMath: ColorMath) {}

    look(palette: CustomScheme | null): BlurLook | null {
        if (palette === null || palette.blur <= 0)
            return null;
        return {
            background: this.colorMath.normalize(palette.background),
            blur: Math.min(100, palette.blur),
            tint: Math.min(MAXIMUM_TINT, Math.max(MINIMUM_TINT, palette.alpha)),
            windows: palette.translucent,
        };
    }

    radius(look: BlurLook): number {
        return Math.max(2, Math.round(look.blur * STRONGEST_RADIUS / 100));
    }

    /** The tinted backgrounds, and the top bar's text in the scheme's ink, which a light tint needs. */
    stylesheet(look: BlurLook): string {
        const [red, green, blue] = this.colorMath.toRgb(look.background);
        const tint = `rgba(${red}, ${green}, ${blue}, ${look.tint})`;
        const ink = this.colorMath.readableForeground(look.background);
        const inkRgb = this.colorMath.toRgb(ink).join(', ');
        return [
            '/* The tint over the blur Theme My GNOME draws behind the Shell\'s surfaces. */',
            `#panel {\n  background-color: ${tint}; }`,
            `#panel .panel-button {\n  color: ${ink}; }`,
            `#panel .panel-button:focus,\n#panel .panel-button:hover {\n  box-shadow: inset 0 0 0 100px rgba(${inkRgb}, 0.17); }`,
            `#panel .panel-button:active,\n#panel .panel-button:checked {\n  box-shadow: inset 0 0 0 100px rgba(${inkRgb}, 0.28); }`,
            `#panel .panel-button#panelActivities .workspace-dot {\n  background-color: ${ink}; }`,
            `.popup-menu-content,\n.quick-settings {\n  background-color: ${tint}; }`,
            `#dashtodockContainer .dash-background {\n  background-color: ${tint}; }`,
            '',
        ].join('\n\n');
    }
}
