import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';

import { MonitorConstraint } from 'resource:///org/gnome/shell/ui/layout.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import { SwitcherList } from 'resource:///org/gnome/shell/ui/switcherPopup.js';

import type { ProfileSummary } from '../../../environment/index.js';
import { _ } from '../../../translation/index.js';

const THUMBNAIL_WIDTH = 192;
const THUMBNAIL_HEIGHT = 108;
const THUMBNAIL_SIZE = `width: ${THUMBNAIL_WIDTH}px; height: ${THUMBNAIL_HEIGHT}px;`;
const FADE_IN_MILLISECONDS = 240;
const FADE_OUT_MILLISECONDS = 200;

/** What the popup does with the user's choice. */
export interface SwitcherChoice {
    chosen(index: number): void;
    cancelled(): void;
}

function card(profile: ProfileSummary): { actor: St.Widget; label: St.Label; thumbnail: St.Widget } {
    const box = new St.BoxLayout({ orientation: Clutter.Orientation.VERTICAL, style_class: 'theme-my-gnome-card' });
    const thumbnail = new St.Widget({
        style_class: profile.dark ? 'theme-my-gnome-thumbnail dark' : 'theme-my-gnome-thumbnail light',
        style: THUMBNAIL_SIZE,
    });
    box.add_child(thumbnail);
    const label = new St.Label({ text: profile.name, style_class: 'theme-my-gnome-card-name', x_align: Clutter.ActorAlign.CENTER });
    box.add_child(label);
    const details = new St.BoxLayout({ style_class: 'theme-my-gnome-card-details', x_align: Clutter.ActorAlign.CENTER });
    details.add_child(new St.Widget({ style_class: 'theme-my-gnome-accent', style: `background-color: ${profile.accent};`, y_align: Clutter.ActorAlign.CENTER }));
    details.add_child(new St.Label({ text: `${profile.scheme} · ${profile.dark ? _('Dark') : _('Light')}`, y_align: Clutter.ActorAlign.CENTER }));
    box.add_child(details);
    return { actor: box, label, thumbnail };
}

const ProfileList = GObject.registerClass(
class ProfileList extends SwitcherList {
    declare private buttons: St.Button[];
    declare private thumbnails: { path: string; widget: St.Widget }[];
    declare private activate: (index: number) => void;
    declare private onHover: (index: number) => void;

    // @ts-expect-error SwitcherList takes its own arguments, which its type declarations leave out.
    override _init(profiles: readonly ProfileSummary[], activate: (index: number) => void, hover: (index: number) => void): void {
        // @ts-expect-error SwitcherList's _init takes whether items are square.
        super._init(false);
        this.activate = activate;
        this.onHover = hover;
        this.thumbnails = [];
        this.buttons = profiles.map(profile => {
            const { actor, label, thumbnail } = card(profile);
            if (profile.wallpaper)
                this.thumbnails.push({ path: profile.wallpaper, widget: thumbnail });
            // @ts-expect-error SwitcherList takes the label actor and returns the card's button.
            const button: St.Button = this.addItem(actor, label);
            button.can_focus = true;
            return button;
        });
    }

    override _itemActivated(index: number): void {
        this.activate(index);
    }

    override _itemEntered(index: number): void {
        this.onHover(index);
    }

    showPreviews(previews: Readonly<Record<string, string>>): void {
        for (const { path, widget } of this.thumbnails) {
            const uri = previews[path];
            if (uri)
                widget.set_style(`${THUMBNAIL_SIZE} background-image: url("${uri}"); background-size: cover;`);
        }
    }

    focusCard(index: number): void {
        this.highlight(index, false);
        this.buttons[index]?.grab_key_focus();
    }
});

/** A profile chooser with explicit confirmation, independent of the Shell's Alt+Tab shortcuts. */
export class ProfileSwitcherPopup {
    private readonly actor: St.Widget;
    private readonly list: InstanceType<typeof ProfileList>;
    private grab: Clutter.Grab | null = null;
    private closing = false;
    private destroyed = false;
    private result: number | null = null;

    constructor(profiles: readonly ProfileSummary[], private selected: number, private readonly choice: SwitcherChoice,
        previews: Promise<Readonly<Record<string, string>>>) {
        this.actor = new St.Widget({ reactive: true, layout_manager: new Clutter.BinLayout() });
        this.actor.add_constraint(new Clutter.BindConstraint({ source: global.stage, coordinate: Clutter.BindCoordinate.ALL }));
        const monitor = new St.Widget({ style_class: 'switcher-popup', layout_manager: new Clutter.BinLayout() });
        monitor.add_constraint(new MonitorConstraint({ primary: true }));
        this.actor.add_child(monitor);
        this.list = new ProfileList(profiles, index => this.close(index), index => this.select(index));
        this.list.set_x_align(Clutter.ActorAlign.CENTER);
        this.list.set_y_align(Clutter.ActorAlign.CENTER);
        this.list.set_opacity(0);
        monitor.add_child(this.list);
        void previews.then(images => {
            if (!this.destroyed)
                this.list.showPreviews(images);
        });

        const keys = new Clutter.KeyController();
        keys.connect('key-press', controller => this.onKeyPress(controller.get_key()[1], profiles.length));
        this.actor.add_action_full('quick-switch-keys', Clutter.EventPhase.CAPTURE, keys);
        Main.layoutManager.connectObject('system-modal-opened', () => this.destroy(), this.actor);
        this.actor.connect('destroy', () => {
            this.destroyed = true;
            const grab = this.grab;
            this.grab = null;
            if (grab)
                Main.popModal(grab);
            if (this.result === null)
                this.choice.cancelled();
            else
                this.choice.chosen(this.result);
        });
    }

    open(): boolean {
        Main.uiGroup.add_child(this.actor);
        const box = this.list.get_allocation_box();
        // Give the chooser a place to paint before it can take control of the keyboard and pointer.
        if (!this.actor.mapped || box.get_width() <= 0 || box.get_height() <= 0)
            return false;
        Main.osdWindowManager.hideAll();
        const grab: Clutter.Grab = Main.pushModal(this.actor);
        this.grab = grab;
        if (grab.revoked)
            return false;
        grab.connect('notify::revoked', grab => {
            if (this.grab === grab && grab.revoked)
                this.destroy();
        });
        this.list.focusCard(this.selected);
        this.list.ease({
            opacity: 255,
            duration: FADE_IN_MILLISECONDS,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: finished => {
                if (!finished && !this.closing && !this.destroyed)
                    this.list.set_opacity(255);
            },
        });
        return true;
    }

    destroy(): void {
        if (this.destroyed)
            return;
        this.destroyed = true;
        this.actor.destroy();
    }

    private onKeyPress(keysym: number, count: number): boolean {
        if (this.closing)
            return Clutter.EVENT_STOP;
        switch (keysym) {
        case Clutter.KEY_Right:
            this.select((this.selected + 1) % count);
            break;
        case Clutter.KEY_Left:
            this.select((this.selected + count - 1) % count);
            break;
        case Clutter.KEY_Return:
        case Clutter.KEY_KP_Enter:
        case Clutter.KEY_ISO_Enter:
        case Clutter.KEY_space:
            this.close(this.selected);
            break;
        case Clutter.KEY_Escape:
            this.close(null);
            break;
        }
        return Clutter.EVENT_STOP;
    }

    private select(index: number): void {
        if (!this.closing && !this.destroyed && index !== this.selected) {
            this.selected = index;
            this.list.focusCard(index);
        }
    }

    private close(index: number | null): void {
        if (this.closing || this.destroyed)
            return;
        this.closing = true;
        this.list.ease({
            opacity: 0,
            duration: FADE_OUT_MILLISECONDS,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: finished => {
                if (!this.destroyed) {
                    if (finished)
                        this.result = index;
                    this.destroy();
                }
            },
        });
    }
}
