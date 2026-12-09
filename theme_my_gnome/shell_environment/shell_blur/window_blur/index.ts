import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

const BLURRED_TYPES = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG];

/** A blurred patch just under one window, the size of its frame, following it as it moves, hides and restacks. */
class Backdrop {
    readonly widget = new St.Widget({ reactive: false });
    private readonly windowSignals: number[] = [];
    private readonly actorSignals: number[] = [];

    constructor(readonly window: Meta.Window, readonly actor: Meta.WindowActor, radius: number) {
        this.widget.add_effect_with_name('theme-my-gnome-blur', new Shell.BlurEffect({ mode: Shell.BlurMode.BACKGROUND, radius, brightness: 1 }));
        this.actor.bind_property('opacity', this.widget, 'opacity', GObject.BindingFlags.SYNC_CREATE);
        for (const signal of ['position-changed', 'size-changed', 'notify::minimized'] as const)
            this.windowSignals.push(window.connect(signal, () => this.sync()));
        for (const signal of ['notify::visible', 'notify::x', 'notify::y'] as const)
            this.actorSignals.push(actor.connect(signal, () => this.sync()));
        this.restack();
        this.sync();
    }

    setRadius(radius: number): void {
        (this.widget.get_effect('theme-my-gnome-blur') as Shell.BlurEffect | null)?.set_radius(radius);
    }

    restack(): void {
        const parent = this.actor.get_parent();
        if (parent === null)
            return;
        if (this.widget.get_parent() !== parent) {
            this.widget.get_parent()?.remove_child(this.widget);
            parent.insert_child_below(this.widget, this.actor);
        } else {
            parent.set_child_below_sibling(this.widget, this.actor);
        }
    }

    sync(): void {
        const frame = this.window.get_frame_rect();
        const buffer = this.window.get_buffer_rect();
        this.widget.set_position(this.actor.x + frame.x - buffer.x, this.actor.y + frame.y - buffer.y);
        this.widget.set_size(frame.width, frame.height);
        this.widget.visible = this.actor.visible && !this.window.minimized;
    }

    destroy(): void {
        for (const id of this.windowSignals)
            this.window.disconnect(id);
        for (const id of this.actorSignals)
            this.actor.disconnect(id);
        this.widget.destroy();
    }
}

/**
 * Blurs the desktop behind app windows while the scheme makes them translucent: each window gets a blurred patch the
 * size of its frame just below it, so only what shows through its translucent background is blurred.
 */
export class WindowBlur {
    private readonly backdrops = new Map<Meta.Window, Backdrop>();
    private radius = 0;
    private windowCreated = 0;
    private restacked = 0;

    enable(radius: number): void {
        this.radius = radius;
        for (const backdrop of this.backdrops.values())
            backdrop.setRadius(radius);
        if (this.windowCreated)
            return;
        this.windowCreated = global.display.connect('window-created', (_display: Meta.Display, window: Meta.Window) => this.track(window));
        this.restacked = global.display.connect('restacked', () => {
            for (const backdrop of this.backdrops.values())
                backdrop.restack();
        });
        for (const actor of global.get_window_actors())
            this.track(actor.get_meta_window());
    }

    disable(): void {
        for (const id of [this.windowCreated, this.restacked])
            if (id)
                global.display.disconnect(id);
        this.windowCreated = 0;
        this.restacked = 0;
        for (const backdrop of this.backdrops.values())
            backdrop.destroy();
        this.backdrops.clear();
    }

    private track(window: Meta.Window | null): void {
        if (window === null || this.backdrops.has(window) || !BLURRED_TYPES.includes(window.get_window_type()))
            return;
        const actor = window.get_compositor_private() as Meta.WindowActor | null;
        if (actor === null)
            return;
        const backdrop = new Backdrop(window, actor, this.radius);
        this.backdrops.set(window, backdrop);
        window.connect('unmanaged', () => {
            this.backdrops.get(window)?.destroy();
            this.backdrops.delete(window);
        });
    }
}
