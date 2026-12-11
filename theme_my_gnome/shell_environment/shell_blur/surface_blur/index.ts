import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import { clearBlur, setBlur } from '../blur_layers/index.js';
import { RoundedCorners } from '../rounded_corners/index.js';
import { SurfaceDim } from '../surface_dim/index.js';
import { ISLAND_CLASS, ISLANDS_CLASS } from '../../top_bar/index.js';

const CORNERS = 'theme-my-gnome-blur-corners';

/**
 * The Shell's surfaces that let the desktop show through in a translucent scheme (the Shell stylesheet's SHELL_SURFACES
 * and OVERVIEW_SURFACES, the menus and the docks): each blurs what is behind it.
 */
const BLURRED_CLASSES = [
    'popup-menu-content', 'quick-settings', 'modal-dialog', 'switcher-list', 'workspace-switcher', 'resize-popup',
    'osd-window', 'candidate-popup-content', 'dash-label', 'notification-banner', 'app-folder-dialog', 'quick-toggle-menu',
];
const BLURRED_NAMES = ['theme-my-gnome-native-dock', 'keyboard'];
/** Dash to Dock's dock. */
const DOCK_CONTAINER = 'dashtodockContainer';
const DOCK_BACKGROUND = 'dash-background';

/**
 * Blurs what is behind the Shell's see-through surfaces. Each blur is a cascade of effects on the surface's own
 * background, drawn before what is on it, so icons and text stay sharp, with its corners rounded as the surface's.
 *
 * GNOME draws the top bar, the dash and every menu (inside its box pointer) off screen first and then copies them to
 * the screen, and every actor is drawn off screen while it fades: a background blur there sees nothing behind it and
 * shows up only once the fade ends. While blurred, the surfaces and what holds them are always drawn straight to the
 * screen, the blur fading with them. Their own setting comes back when the blur goes.
 *
 * The surfaces come and go (menus, dialogs, popups, notifications, tooltips): the Shell's chrome is watched for the
 * actors added to it, apart from the windows, the lock screen and the overview's own insides.
 */
export class SurfaceBlur {
    private readonly blurred = new Set<Clutter.Actor>();
    /** Actors drawn straight to the screen for the blur, with the setting they had. */
    private readonly redirected = new Map<Clutter.Actor, Clutter.OffscreenRedirect>();
    /** Containers watched for what is added to them, with their signal. */
    private readonly watched = new Map<Clutter.Actor, number>();
    private readonly dim = new SurfaceDim();
    private radii: readonly number[] = [];
    private panelClass = 0;

    enable(radii: readonly number[]): void {
        this.radii = radii;
        this.onScreen(Main.panel);
        this.syncPanel();
        if (this.panelClass === 0)
            this.panelClass = Main.panel.connect('notify::style-class', () => this.syncPanel());
        this.scan(Main.layoutManager.uiGroup, false);
        this.blurOverviewDash();
        for (const actor of this.blurred)
            setBlur(actor, radii, Shell.BlurMode.BACKGROUND);
    }

    disable(): void {
        if (this.panelClass !== 0)
            Main.panel.disconnect(this.panelClass);
        this.panelClass = 0;
        for (const [actor, id] of this.watched)
            actor.disconnect(id);
        this.watched.clear();
        this.dim.disable();
        for (const actor of this.blurred) {
            clearBlur(actor);
            actor.remove_effect_by_name(CORNERS);
        }
        this.blurred.clear();
        for (const [actor, redirect] of this.redirected)
            actor.set_offscreen_redirect(redirect);
        this.redirected.clear();
    }

    private skipped(actor: Clutter.Actor): boolean {
        return actor === global.window_group || actor === global.top_window_group || actor === Main.layoutManager.screenShieldGroup;
    }

    private scan(actor: Clutter.Actor, inDock: boolean): void {
        if (this.skipped(actor))
            return;
        if (actor instanceof St.Widget && actor.name === DOCK_CONTAINER)
            inDock = true;
        if (actor instanceof St.Widget && (BLURRED_CLASSES.some(name => actor.has_style_class_name(name)) || BLURRED_NAMES.includes(actor.name ?? ''))) {
            this.blur(actor);
        } else if (inDock && actor instanceof St.Widget && actor.has_style_class_name(DOCK_BACKGROUND)) {
            const dash = actor.get_parent();
            if (dash !== null)
                this.onScreen(dash);
            this.blur(actor);
        }
        // The overview's insides are many and change all the time: only what is put straight in it is looked at.
        const overview = actor === Main.layoutManager.overviewGroup;
        if (!overview || inDock)
            for (const child of actor.get_children())
                this.scan(child, inDock);
        this.watch(actor, inDock, overview);
    }

    /**
     * The overview's own dash: inside the overview, which is not scanned. It floats over the windows and the app grid
     * (Grid My Gnome), not only over the wallpaper, so its background blurs what is behind it as well. GNOME draws
     * the dash off screen always: it is drawn straight to the screen while blurred.
     */
    private blurOverviewDash(): void {
        const dash: Clutter.Actor | undefined = Main.overview.dash;
        if (!(dash instanceof Clutter.Actor))
            return;
        const background = dash.get_children()
            .find(child => child instanceof St.Widget && child.has_style_class_name(DOCK_BACKGROUND));
        if (background === undefined)
            return;
        this.onScreen(dash);
        this.blur(background);
    }

    private watch(actor: Clutter.Actor, inDock: boolean, shallow: boolean): void {
        if (this.watched.has(actor))
            return;
        const id = actor.connect('child-added', (_actor: Clutter.Actor, child: Clutter.Actor) => {
            if (shallow) {
                // Folders open in the overview as dialogs put straight in it.
                if (child instanceof St.Widget && BLURRED_CLASSES.some(name => child.has_style_class_name(name)))
                    this.blur(child);
                return;
            }
            this.scan(child, inDock);
        });
        this.watched.set(actor, id);
        actor.connect('destroy', () => this.watched.delete(actor));
    }

    /**
     * The top bar is blurred whole, or, while it draws floating islands (TopBar), each island alone: the bar between
     * them is see-through.
     */
    private syncPanel(): void {
        const islands = Main.panel.has_style_class_name(ISLANDS_CLASS);
        if (islands)
            this.unblur(Main.panel);
        else
            this.blur(Main.panel);
        for (const group of Main.panel.get_children()) {
            if (islands && group instanceof St.Widget && group.has_style_class_name(ISLAND_CLASS))
                this.blur(group);
            else
                this.unblur(group);
        }
    }

    private unblur(actor: Clutter.Actor): void {
        if (!this.blurred.delete(actor))
            return;
        clearBlur(actor);
        actor.remove_effect_by_name(CORNERS);
    }

    private onScreen(actor: Clutter.Actor): void {
        if (this.redirected.has(actor))
            return;
        this.redirected.set(actor, actor.get_offscreen_redirect());
        actor.set_offscreen_redirect(0 as Clutter.OffscreenRedirect);
        actor.connect('destroy', () => this.redirected.delete(actor));
    }

    private blur(actor: Clutter.Actor): void {
        if (this.blurred.has(actor))
            return;
        // Before the blurs: it saves the desktop under the corners before they draw.
        actor.add_effect_with_name(CORNERS, new RoundedCorners());
        setBlur(actor, this.radii, Shell.BlurMode.BACKGROUND);
        this.blurred.add(actor);
        actor.connect('destroy', () => this.blurred.delete(actor));
        // A menu sits in a box pointer drawn off screen, and the surface or what holds it fades in and out, drawn off
        // screen while it does: they are all drawn straight to the screen, fading with what is under them.
        const uiGroup = Main.layoutManager.uiGroup;
        for (let current: Clutter.Actor | null = actor; current !== null && current !== uiGroup; current = current.get_parent()) {
            if ((current.get_offscreen_redirect() as number) !== 0)
                this.onScreen(current);
        }
        // After the blurs: what darkens the surface (a quick settings submenu opening) darkens it on screen.
        this.dim.follow(actor, uiGroup);
    }
}
