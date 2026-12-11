import type { CustomScheme } from '../../models/index.js';

/** How the Shell blurs what is behind its surfaces and the windows, from the color scheme. */
export interface BlurLook {
    /** The scheme's blur, from 1 to 100. */
    readonly blur: number;
}

/** The Shell's blur radius at the scheme's strongest blur, in pixels. */
const STRONGEST_RADIUS = 120;
/**
 * The first blur of a cascade: small enough that GNOME Shell blurs it at full size. Each next one doubles, so each
 * shrinks what it blurs no more than the blur before it already smoothed.
 */
const FIRST_RADIUS = 12;

/**
 * The blur Theme My GNOME draws itself, in place of Blur my Shell, wherever a translucent scheme lets the desktop show
 * through: behind app windows and their menus, dropdowns and tooltips, and behind the Shell's top bar, menus, dock,
 * dialogs, popups and overview. The surfaces keep the scheme's own colors and opacity; the blur only softens what
 * shows through them. An opaque scheme, or one without blur, leaves the Shell unblurred.
 */
export class ShellBlurStyle {
    look(palette: CustomScheme | null): BlurLook | null {
        if (palette === null || palette.blur <= 0 || !palette.translucent)
            return null;
        return { blur: Math.min(100, palette.blur) };
    }

    radius(look: BlurLook): number {
        return Math.max(2, Math.round(look.blur * STRONGEST_RADIUS / 100));
    }

    /**
     * The radii of a cascade of blurs that together blur as much as one of radius. GNOME Shell shrinks what it blurs
     * more the stronger the blur, so one strong blur samples the desktop coarsely and shimmers as anything behind it
     * moves; blurs of doubling radius, each over the one before, shrink only what is already smooth. Blurs add up
     * as the root of the sum of their squares.
     */
    cascade(radius: number): number[] {
        const radii: number[] = [];
        let left = radius * radius;
        let next = FIRST_RADIUS;
        while (left > 4 * next * next) {
            radii.push(next);
            left -= next * next;
            next *= 2;
        }
        radii.push(Math.max(1, Math.round(Math.sqrt(left))));
        return radii;
    }
}
