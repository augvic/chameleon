import Clutter from 'gi://Clutter';
import type Gio from 'gi://Gio';

import type { Logger } from '../../logger/index.js';
import type { BlurLook, ShellBlurStyle } from '../../palette/index.js';
import type { Preferences } from '../../preferences/index.js';
import type { OverviewBackdrop } from '../overview_backdrop/index.js';
import { SurfaceBlur } from './surface_blur/index.js';
import { WindowBlur } from './window_blur/index.js';

/**
 * Theme My GNOME's own blur, in place of Blur my Shell: it follows the look last applied, kept in the extension's
 * settings, so it comes back when GNOME Shell starts and changes the moment a new look is applied. It blurs wherever
 * the scheme lets the desktop show through: app windows and their popups, the Shell's surfaces and the overview.
 */
export class ShellBlur {
    private readonly surfaces = new SurfaceBlur();
    private readonly windows = new WindowBlur();
    private changed = 0;
    private wholeRedraws = false;

    constructor(
        private readonly settings: Gio.Settings,
        private readonly preferences: Preferences,
        private readonly style: ShellBlurStyle,
        private readonly backdrop: OverviewBackdrop,
        private readonly logger: Logger,
    ) {}

    enable(): void {
        this.changed = this.settings.connect('changed::shell-blur', () => this.update());
        this.update();
    }

    disable(): void {
        if (this.changed)
            this.settings.disconnect(this.changed);
        this.changed = 0;
        this.clear();
    }

    private update(): void {
        const look = this.read();
        if (look === null) {
            this.clear();
            return;
        }
        const radii = this.style.cascade(this.style.radius(look));
        this.redrawWhole(true);
        this.surfaces.enable(radii);
        this.windows.enable(radii);
        this.backdrop.setBlur(radii);
    }

    private clear(): void {
        this.backdrop.setBlur(null);
        this.windows.disable();
        this.surfaces.disable();
        this.redrawWhole(false);
    }

    /**
     * GNOME Shell redraws only the part of the screen that changed, and a background blur reads what is on screen
     * around it: outside that part it would read the last frame, with its own blur and whatever was over it already
     * drawn there. It showed as smeared bands and blocks while a window behind scrolled or moved, hover highlights left
     * behind on the dock, and blur flickering in windows (a screenshot redraws everything, so it never showed them).
     * While anything is blurred, the screen is redrawn whole whenever it is redrawn at all.
     */
    private redrawWhole(whole: boolean): void {
        if (whole === this.wholeRedraws)
            return;
        this.wholeRedraws = whole;
        const none = 0 as Clutter.DebugFlag & Clutter.PickDebugFlag;
        if (whole)
            Clutter.add_debug_flags(none, Clutter.DrawDebugFlag.DISABLE_CLIPPED_REDRAWS, none);
        else
            Clutter.remove_debug_flags(none, Clutter.DrawDebugFlag.DISABLE_CLIPPED_REDRAWS, none);
        global.stage.queue_redraw();
    }

    private read(): BlurLook | null {
        const text = this.preferences.shellBlur();
        if (!text)
            return null;
        try {
            const look = JSON.parse(text) as BlurLook & { windows?: boolean };
            // Saved before only translucent schemes blurred: an opaque one has nothing to blur behind.
            return look.windows === false ? null : look;
        } catch (error) {
            this.logger.error('The blur setting cannot be read', error);
            return null;
        }
    }
}
