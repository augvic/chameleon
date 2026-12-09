import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';

import * as SwitcherPopup from 'resource:///org/gnome/shell/ui/switcherPopup.js';

import type { ProfileSummary } from '../../../environment/index.js';
import { _ } from '../../../translation/index.js';

const THUMBNAIL_WIDTH = 192;
const THUMBNAIL_HEIGHT = 108;

/** What the popup does with the user's choice. */
export interface SwitcherChoice {
    chosen(index: number): void;
    cancelled(): void;
}

function card(profile: ProfileSummary): { actor: St.Widget; label: St.Label } {
    const box = new St.BoxLayout({ orientation: Clutter.Orientation.VERTICAL, style_class: 'theme-my-gnome-card' });
    const picture = profile.wallpaper ? `background-image: url("file://${encodeURI(profile.wallpaper)}"); background-size: cover;` : '';
    box.add_child(new St.Widget({
        style_class: profile.dark ? 'theme-my-gnome-thumbnail dark' : 'theme-my-gnome-thumbnail light',
        style: `width: ${THUMBNAIL_WIDTH}px; height: ${THUMBNAIL_HEIGHT}px; ${picture}`,
    }));
    const label = new St.Label({ text: profile.name, style_class: 'theme-my-gnome-card-name', x_align: Clutter.ActorAlign.CENTER });
    box.add_child(label);
    const details = new St.BoxLayout({ style_class: 'theme-my-gnome-card-details', x_align: Clutter.ActorAlign.CENTER });
    details.add_child(new St.Widget({ style_class: 'theme-my-gnome-accent', style: `background-color: ${profile.accent};`, y_align: Clutter.ActorAlign.CENTER }));
    details.add_child(new St.Label({ text: `${profile.scheme} · ${profile.dark ? _('Dark') : _('Light')}`, y_align: Clutter.ActorAlign.CENTER }));
    box.add_child(details);
    return { actor: box, label };
}

const ProfileList = GObject.registerClass(
class ProfileList extends SwitcherPopup.SwitcherList {
    // @ts-expect-error SwitcherList takes its own arguments, which its type declarations leave out.
    override _init(profiles: readonly ProfileSummary[]): void {
        // @ts-expect-error SwitcherList's _init takes whether items are square.
        super._init(false);
        for (const profile of profiles) {
            const { actor, label } = card(profile);
            this.addItem(actor, label as never);
        }
    }
});

/**
 * The quick switcher, as quick as Alt+Tab: each press of the shortcut moves to the next profile. It waits for a
 * choice: a click on a card, Enter, or letting go of the shortcut after cycling applies it (after a single press it
 * stays up so it can be seen); Escape or a click elsewhere cancels.
 */
export const ProfileSwitcherPopup = GObject.registerClass(
class ProfileSwitcherPopup extends SwitcherPopup.SwitcherPopup {
    declare private choice: SwitcherChoice;
    declare private shortcut: number;
    declare private startIndex: number;
    declare private presses: number;
    declare private opening: boolean;
    declare private finishedWhileOpening: boolean;
    declare private decided: boolean;

    // @ts-expect-error SwitcherPopup takes its items, which its type declarations leave out.
    override _init(profiles: readonly ProfileSummary[], startIndex: number, shortcut: number, choice: SwitcherChoice): void {
        super._init([...profiles]);
        this.choice = choice;
        this.shortcut = shortcut;
        this.startIndex = startIndex;
        this.presses = 1;
        this.opening = false;
        this.finishedWhileOpening = false;
        this.decided = false;
        // @ts-expect-error The list the base class lays out and highlights, missing from its type declarations.
        this._switcherList = new ProfileList(profiles);
        this.connect('destroy', () => {
            if (!this.decided)
                this.choice.cancelled();
        });
    }

    override show(backward = false, binding?: unknown, mask?: unknown): boolean {
        this.opening = true;
        const shown = super.show(backward, binding, mask);
        this.opening = false;
        if (this.finishedWhileOpening)
            // The shortcut was let go before the switcher had the keyboard: it stays up, like after a single press.
            // @ts-expect-error The base class's modifier mask.
            this._modifierMask = 0;
        return shown;
    }

    override _initialSelection(): void {
        this._select(this.startIndex);
    }

    override _keyPressHandler(keysym: number, action: number): typeof Clutter.EVENT_PROPAGATE | typeof Clutter.EVENT_STOP {
        if (action === this.shortcut) {
            this.presses++;
            this._select(this._next());
        } else if (keysym === Clutter.KEY_Right) {
            this._select(this._next());
        } else if (keysym === Clutter.KEY_Left) {
            this._select(this._previous());
        } else {
            return Clutter.EVENT_PROPAGATE;
        }
        return Clutter.EVENT_STOP;
    }

    override _onModifierChange(controller: Clutter.KeyController): void {
        // @ts-expect-error The base class's modifier mask.
        const mask = this._modifierMask as number;
        if (!mask)
            return;
        const [, pressed, latched, locked] = controller.get_state();
        if (((pressed | latched | locked) & mask) !== 0)
            return;
        // Letting go confirms only while cycling, like holding Alt and tapping Tab.
        if (this.presses > 1)
            this._finish(Clutter.get_current_event_time());
        else
            // @ts-expect-error The base class's modifier mask.
            this._modifierMask = 0;
    }

    override _finish(timestamp: number): void {
        if (this.opening) {
            this.finishedWhileOpening = true;
            return;
        }
        this.decided = true;
        // @ts-expect-error The base class's selection.
        const index = this._selectedIndex as number;
        super._finish(timestamp);
        this.choice.chosen(index);
    }
});
