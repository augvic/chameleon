import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import { clearBlur, setBlur } from '../shell_blur/blur_layers/index.js';

const TINT = 'theme-my-gnome-overview-tint';

/** Anything signals can be connected to; Main.overview and Main.layoutManager are no GObjects in the typings. */
interface SignalSource {
    connect(signal: string, callback: () => void): number;
    disconnect(id: number): void;
}

/**
 * The wallpaper behind the overview and app grid, under a tint in the scheme's background. GNOME hides the desktop
 * while the overview is open and paints the overview a solid gray, so a translucent scheme has nothing to let show
 * through there. The tint's color comes from the Shell stylesheet: only a see-through one shows the wallpaper; a
 * solid or missing one leaves the overview as GNOME draws it. With the scheme's blur, the wallpaper is blurred.
 */
export class OverviewBackdrop {
    private backdrop: Clutter.Actor | null = null;
    private wallpapers: Meta.BackgroundGroup | null = null;
    private tint: St.Widget | null = null;
    private managers: Background.BackgroundManager[] = [];
    private radii: readonly number[] | null = null;
    private readonly signals: [SignalSource, number][] = [];

    enable(): void {
        if (this.backdrop !== null)
            return;
        const overview = Main.layoutManager.overviewGroup;
        this.backdrop = new Clutter.Actor({ name: 'theme-my-gnome-overview-backdrop', reactive: false });
        this.wallpapers = new Meta.BackgroundGroup({ visible: false });
        this.tint = new St.Widget({ name: TINT, reactive: false });
        this.tint.add_constraint(new Clutter.BindConstraint({ source: global.stage, coordinate: Clutter.BindCoordinate.SIZE }));
        this.backdrop.add_child(this.wallpapers);
        this.backdrop.add_child(this.tint);
        overview.insert_child_at_index(this.backdrop, 0);
        this.watch(this.tint, 'style-changed', () => this.sync());
        this.watch(Main.layoutManager, 'monitors-changed', () => this.build());
        this.watch(Main.overview, 'showing', () => this.sync());
        this.build();
        this.sync();
        this.setBlur(this.radii);
    }

    disable(): void {
        for (const [source, id] of this.signals.splice(0))
            source.disconnect(id);
        this.clearManagers();
        this.backdrop?.destroy();
        this.backdrop = null;
        this.wallpapers = null;
        this.tint = null;
    }

    /** The cascade of blurs the wallpaper takes (ShellBlurStyle.cascade), or null for none. */
    setBlur(radii: readonly number[] | null): void {
        this.radii = radii;
        if (this.wallpapers === null)
            return;
        // The wallpaper itself is blurred, not what is on screen behind it: still, it is blurred once and kept.
        if (radii === null)
            clearBlur(this.wallpapers);
        else
            setBlur(this.wallpapers, radii, Shell.BlurMode.ACTOR);
    }

    private watch(source: object, signal: string, callback: () => void): void {
        const target = source as SignalSource;
        this.signals.push([target, target.connect(signal, callback)]);
    }

    private build(): void {
        this.clearManagers();
        if (this.wallpapers === null || !this.wallpapers.visible)
            return;
        for (let monitorIndex = 0; monitorIndex < Main.layoutManager.monitors.length; monitorIndex++)
            this.managers.push(new Background.BackgroundManager({ container: this.wallpapers, monitorIndex, vignette: false }));
    }

    private clearManagers(): void {
        for (const manager of this.managers.splice(0))
            manager.destroy();
    }

    /**
     * The wallpapers are shown, and made, only while the stylesheet makes the tint see-through. The tint itself
     * stays, transparent unless the stylesheet colors it: St restyles only the widgets it shows.
     */
    private sync(): void {
        if (this.tint === null || this.wallpapers === null || this.tint.get_stage() === null)
            return;
        const alpha = this.tint.get_theme_node().get_background_color().alpha;
        const translucent = alpha > 0 && alpha < 255;
        if (translucent === this.wallpapers.visible)
            return;
        this.wallpapers.visible = translucent;
        this.build();
    }
}
