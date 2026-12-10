import type Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const EFFECT = 'theme-my-gnome-blur';
/** Menus, quick settings included: they draw on screen, so the blur goes on them directly. */
const MENU_CLASSES = ['popup-menu-content', 'quick-settings'];
/** Dash to Dock's dock; the overview's own dash sits on the overview's background and is left as GNOME draws it. */
const DOCK_CONTAINER = 'dashtodockContainer';
const DOCK_BACKGROUND = 'dash-background';

function blurEffect(radius: number): Shell.BlurEffect {
    return new Shell.BlurEffect({ mode: Shell.BlurMode.BACKGROUND, radius, brightness: 1 });
}

/**
 * A blurred patch that lies under a surface without being inside it. The top bar and the dash draw themselves off
 * screen first, where a background blur sees nothing behind them (the dash comes out white), so the patch is a
 * widget of its own in the Shell's top layer, just below the surface's top-level actor, following the surface's place
 * and size as it and its parents move (the dock sliding in and out) and hiding when it does.
 */
class Backdrop {
    readonly widget = new St.Widget({ reactive: false });
    private readonly signals: [Clutter.Actor, number][] = [];
    private readonly overviewSignals: number[] = [];

    constructor(private readonly target: Clutter.Actor, radius: number, private readonly hiddenInOverview: boolean) {
        this.widget.add_effect_with_name(EFFECT, blurEffect(radius));
        let top: Clutter.Actor = target;
        for (let actor: Clutter.Actor | null = target; actor !== null && actor !== Main.layoutManager.uiGroup; actor = actor.get_parent()) {
            top = actor;
            for (const signal of ['notify::allocation', 'notify::visible', 'notify::opacity', 'notify::mapped'] as const)
                this.signals.push([actor, actor.connect(signal, () => this.sync())]);
        }
        Main.layoutManager.uiGroup.insert_child_below(this.widget, top);
        if (hiddenInOverview)
            for (const signal of ['showing', 'shown', 'hiding', 'hidden'] as const)
                this.overviewSignals.push(Main.overview.connect(signal, () => this.sync()));
        this.sync();
    }

    setRadius(radius: number): void {
        (this.widget.get_effect(EFFECT) as Shell.BlurEffect | null)?.set_radius(radius);
    }

    sync(): void {
        const [x, y] = this.target.get_transformed_position();
        const [width, height] = this.target.get_transformed_size();
        this.widget.set_position(Math.round(x), Math.round(y));
        this.widget.set_size(Math.round(width), Math.round(height));
        this.widget.opacity = this.target.get_paint_opacity();
        const overview = this.hiddenInOverview && (Main.overview.visible || Main.overview.animationInProgress);
        this.widget.visible = this.target.is_mapped() && !overview;
    }

    destroy(): void {
        for (const [actor, id] of this.signals)
            actor.disconnect(id);
        for (const id of this.overviewSignals)
            Main.overview.disconnect(id);
        this.widget.destroy();
    }
}

/** Blurs what is behind the top bar, the menus and the dock; the stylesheet tints them. */
export class SurfaceBlur {
    private readonly blurred = new Set<Clutter.Actor>();
    private readonly backdrops = new Map<Clutter.Actor, Backdrop>();
    /** Dash to Dock's docks, watched for the parts it adds after placing them. */
    private readonly docks = new Map<Clutter.Actor, number>();
    private childAdded = 0;
    private radius = 0;

    enable(radius: number): void {
        this.radius = radius;
        // GNOME shows the panel without a background in the overview: no blur there either.
        this.follow(Main.panel, true);
        this.scan(Main.layoutManager.uiGroup);
        if (!this.childAdded)
            this.childAdded = Main.layoutManager.uiGroup.connect('child-added', (_group: Clutter.Actor, child: Clutter.Actor) => this.scan(child));
        for (const actor of this.blurred)
            (actor.get_effect(EFFECT) as Shell.BlurEffect | null)?.set_radius(radius);
        for (const backdrop of this.backdrops.values())
            backdrop.setRadius(radius);
    }

    disable(): void {
        if (this.childAdded)
            Main.layoutManager.uiGroup.disconnect(this.childAdded);
        this.childAdded = 0;
        for (const [dock, id] of this.docks)
            dock.disconnect(id);
        this.docks.clear();
        for (const actor of this.blurred)
            actor.remove_effect_by_name(EFFECT);
        this.blurred.clear();
        for (const backdrop of this.backdrops.values())
            backdrop.destroy();
        this.backdrops.clear();
    }

    private scan(actor: Clutter.Actor, inDock = false): void {
        if (actor instanceof St.Widget && actor.name === DOCK_CONTAINER)
            inDock = true;
        if (actor instanceof St.Widget && MENU_CLASSES.some(name => actor.has_style_class_name(name)))
            this.blur(actor);
        else if (inDock && actor instanceof St.Widget && actor.has_style_class_name(DOCK_BACKGROUND))
            this.follow(actor, false);
        for (const child of actor.get_children())
            this.scan(child, inDock);
        if (actor instanceof St.Widget && actor.name === DOCK_CONTAINER && !this.docks.has(actor)) {
            // Dash to Dock fills its dock after placing it.
            this.docks.set(actor, actor.connect('child-added', (_actor: Clutter.Actor, child: Clutter.Actor) => this.scan(child, true)));
            actor.connect('destroy', () => this.docks.delete(actor));
        }
    }

    private blur(actor: Clutter.Actor): void {
        if (this.blurred.has(actor))
            return;
        actor.add_effect_with_name(EFFECT, blurEffect(this.radius));
        this.blurred.add(actor);
        actor.connect('destroy', () => this.blurred.delete(actor));
    }

    private follow(actor: Clutter.Actor, hiddenInOverview: boolean): void {
        if (this.backdrops.has(actor))
            return;
        this.backdrops.set(actor, new Backdrop(actor, this.radius, hiddenInOverview));
        actor.connect('destroy', () => {
            this.backdrops.get(actor)?.destroy();
            this.backdrops.delete(actor);
        });
    }
}
