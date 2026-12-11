import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import { InjectionManager } from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Workspace from 'resource:///org/gnome/shell/ui/workspace.js';

import { setBlur } from '../blur_layers/index.js';

/** App windows, and the menus, dropdowns, combo box lists and tooltips that float over them. */
const BLURRED_TYPES = [
    Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY,
    Meta.WindowType.MENU, Meta.WindowType.DROPDOWN_MENU, Meta.WindowType.POPUP_MENU, Meta.WindowType.COMBO, Meta.WindowType.TOOLTIP,
];

/** A blurred patch just under one window, the size of its frame, following it as it moves, hides and restacks. */
class Backdrop {
    readonly widget = new St.Widget({ reactive: false });
    private readonly windowSignals: number[] = [];
    private readonly actorSignals: number[] = [];

    constructor(readonly window: Meta.Window, readonly actor: Meta.WindowActor, radii: readonly number[]) {
        setBlur(this.widget, radii, Shell.BlurMode.BACKGROUND);
        this.actor.bind_property('opacity', this.widget, 'opacity', GObject.BindingFlags.SYNC_CREATE);
        for (const signal of ['position-changed', 'size-changed', 'notify::minimized'] as const)
            this.windowSignals.push(window.connect(signal, () => this.sync()));
        for (const signal of ['notify::visible', 'notify::x', 'notify::y'] as const)
            this.actorSignals.push(actor.connect(signal, () => this.sync()));
        this.restack();
        this.sync();
    }

    setRadii(radii: readonly number[]): void {
        setBlur(this.widget, radii, Shell.BlurMode.BACKGROUND);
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
 * Blurs the desktop behind app windows, and their menus, dropdowns and tooltips, while the scheme makes them
 * translucent: each gets a blurred patch the size of its frame just below it, so only what shows through its
 * translucent background is blurred. An opaque window hides its patch.
 *
 * The overview shows windows as previews, copies of the window alone: each preview gets a patch of its own, just under
 * its copy, made as the overview makes the preview.
 */
export class WindowBlur {
    private readonly backdrops = new Map<Meta.Window, Backdrop>();
    private radii: readonly number[] = [];
    private windowCreated = 0;
    private readonly injections = new InjectionManager();
    private readonly previews = new Set<St.Widget>();
    private injected = false;
    private restacked = 0;

    enable(radii: readonly number[]): void {
        this.radii = radii;
        for (const backdrop of this.backdrops.values())
            backdrop.setRadii(radii);
        for (const patch of this.previews)
            setBlur(patch, radii, Shell.BlurMode.BACKGROUND);
        this.injectPreviews();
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
        this.injections.clear();
        this.injected = false;
        for (const patch of this.previews)
            patch.destroy();
        this.previews.clear();
    }

    private injectPreviews(): void {
        if (this.injected)
            return;
        this.injected = true;
        const blur = this;
        this.injections.overrideMethod(Workspace.Workspace.prototype, '_addWindowClone', original => function (this: Workspace.Workspace, metaWindow: Meta.Window) {
            const preview = original.call(this, metaWindow);
            try {
                blur.underPreview(preview, metaWindow);
            } catch (error) {
                console.warn(`[theme-my-gnome] Could not blur behind a window preview: ${error instanceof Error ? error.message : String(error)}`);
            }
            return preview;
        });
    }

    /** A blurred patch under a preview's copy of its window, following the copy's size and place. */
    private underPreview(preview: Shell.WindowPreview, window: Meta.Window): void {
        const container = preview.window_container;
        if (container === null || !BLURRED_TYPES.includes(window.get_window_type()))
            return;
        const patch = new St.Widget({ reactive: false });
        patch.add_constraint(new Clutter.BindConstraint({ source: container, coordinate: Clutter.BindCoordinate.ALL }));
        preview.insert_child_below(patch, container);
        setBlur(patch, this.radii, Shell.BlurMode.BACKGROUND);
        this.previews.add(patch);
        patch.connect('destroy', () => this.previews.delete(patch));
    }

    private track(window: Meta.Window | null): void {
        if (window === null || this.backdrops.has(window) || !BLURRED_TYPES.includes(window.get_window_type()))
            return;
        const actor = window.get_compositor_private() as Meta.WindowActor | null;
        if (actor === null)
            return;
        const backdrop = new Backdrop(window, actor, this.radii);
        this.backdrops.set(window, backdrop);
        window.connect('unmanaged', () => {
            this.backdrops.get(window)?.destroy();
            this.backdrops.delete(window);
        });
    }
}
