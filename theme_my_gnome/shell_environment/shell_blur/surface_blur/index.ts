import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const EFFECT = 'theme-my-gnome-blur';
/** Menus, quick settings included. */
const MENU_CLASSES = ['popup-menu-content', 'quick-settings'];
/** Dash to Dock's dock; the overview's own dash sits on the overview's background and is left as GNOME draws it. */
const DOCK_CONTAINER = 'dashtodockContainer';
const DOCK_BACKGROUND = 'dash-background';

/**
 * Blurs what is behind the top bar, the menus and the dock; the stylesheet tints them. Each blur is an effect on the
 * surface's own background, drawn before what is on it, so icons and text stay sharp.
 *
 * GNOME draws the top bar and the dash off screen first and then copies them to the screen, and a background blur
 * there sees nothing behind it (the dash comes out white): while blurred, they are drawn straight to the screen, off
 * screen only while they fade, as other actors are. Their own setting comes back when the blur goes.
 */
export class SurfaceBlur {
    private readonly blurred = new Set<Clutter.Actor>();
    /** Actors drawn straight to the screen for the blur, with the setting they had. */
    private readonly redirected = new Map<Clutter.Actor, Clutter.OffscreenRedirect>();
    /** Dash to Dock's docks, watched for the parts it adds after placing them. */
    private readonly docks = new Map<Clutter.Actor, number>();
    private childAdded = 0;
    private radius = 0;

    enable(radius: number): void {
        this.radius = radius;
        this.onScreen(Main.panel);
        this.blur(Main.panel);
        this.scan(Main.layoutManager.uiGroup);
        if (!this.childAdded)
            this.childAdded = Main.layoutManager.uiGroup.connect('child-added', (_group: Clutter.Actor, child: Clutter.Actor) => this.scan(child));
        for (const actor of this.blurred)
            (actor.get_effect(EFFECT) as Shell.BlurEffect | null)?.set_radius(radius);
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
        for (const [actor, redirect] of this.redirected)
            actor.set_offscreen_redirect(redirect);
        this.redirected.clear();
    }

    private scan(actor: Clutter.Actor, inDock = false): void {
        if (actor instanceof St.Widget && actor.name === DOCK_CONTAINER)
            inDock = true;
        if (actor instanceof St.Widget && MENU_CLASSES.some(name => actor.has_style_class_name(name))) {
            this.blur(actor);
        } else if (inDock && actor instanceof St.Widget && actor.has_style_class_name(DOCK_BACKGROUND)) {
            const dash = actor.get_parent();
            if (dash !== null)
                this.onScreen(dash);
            this.blur(actor);
        }
        for (const child of actor.get_children())
            this.scan(child, inDock);
        if (actor instanceof St.Widget && actor.name === DOCK_CONTAINER && !this.docks.has(actor)) {
            // Dash to Dock fills its dock after placing it.
            this.docks.set(actor, actor.connect('child-added', (_actor: Clutter.Actor, child: Clutter.Actor) => this.scan(child, true)));
            actor.connect('destroy', () => this.docks.delete(actor));
        }
    }

    private onScreen(actor: Clutter.Actor): void {
        if (this.redirected.has(actor))
            return;
        this.redirected.set(actor, actor.get_offscreen_redirect());
        actor.set_offscreen_redirect(Clutter.OffscreenRedirect.AUTOMATIC_FOR_OPACITY);
        actor.connect('destroy', () => this.redirected.delete(actor));
    }

    private blur(actor: Clutter.Actor): void {
        if (this.blurred.has(actor))
            return;
        actor.add_effect_with_name(EFFECT, new Shell.BlurEffect({ mode: Shell.BlurMode.BACKGROUND, radius: this.radius, brightness: 1 }));
        this.blurred.add(actor);
        actor.connect('destroy', () => this.blurred.delete(actor));
    }
}
