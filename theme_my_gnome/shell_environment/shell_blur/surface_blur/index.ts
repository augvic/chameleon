import type Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const EFFECT = 'theme-my-gnome-blur';
/** The surfaces blurred: menus (quick settings included) and Dash to Dock's background. */
const SURFACE_CLASSES = ['popup-menu-content', 'quick-settings', 'dash-background'];

/** Blurs what is behind the top bar, the menus and the dock; the stylesheet tints them. */
export class SurfaceBlur {
    private readonly blurred = new Set<Clutter.Actor>();
    private childAdded = 0;
    private radius = 0;

    enable(radius: number): void {
        this.radius = radius;
        this.blur(Main.panel);
        this.scan(Main.uiGroup);
        if (!this.childAdded)
            this.childAdded = Main.uiGroup.connect('child-added', (_group: Clutter.Actor, child: Clutter.Actor) => this.scan(child));
        for (const actor of this.blurred)
            (actor.get_effect(EFFECT) as Shell.BlurEffect | null)?.set_radius(radius);
    }

    disable(): void {
        if (this.childAdded)
            Main.uiGroup.disconnect(this.childAdded);
        this.childAdded = 0;
        for (const actor of this.blurred)
            actor.remove_effect_by_name(EFFECT);
        this.blurred.clear();
    }

    private scan(actor: Clutter.Actor): void {
        if (actor instanceof St.Widget && SURFACE_CLASSES.some(name => actor.has_style_class_name(name)))
            this.blur(actor);
        for (const child of actor.get_children())
            this.scan(child);
    }

    private blur(actor: Clutter.Actor): void {
        if (this.blurred.has(actor))
            return;
        actor.add_effect_with_name(EFFECT, new Shell.BlurEffect({ mode: Shell.BlurMode.BACKGROUND, radius: this.radius, brightness: 1 }));
        this.blurred.add(actor);
        actor.connect('destroy', () => this.blurred.delete(actor));
    }
}
