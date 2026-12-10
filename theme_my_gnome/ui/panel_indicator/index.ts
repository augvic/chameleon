import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import type { ProfileSwitcher } from '../profile_switcher/index.js';
import { _ } from '../../translation/index.js';

const UUID = 'theme-my-gnome@augvic';

/** Theme My GNOME's chameleon in the top bar: its menu switches profiles and opens the preferences. */
export class PanelIndicator {
    private button: PanelMenu.Button | null = null;
    private pending = 0;

    constructor(private readonly switcher: ProfileSwitcher, private readonly directory: string, private readonly openPreferences: () => void) {}

    enable(): void {
        const button = new PanelMenu.Button(0.5, 'Theme My GNOME', false);
        button.add_child(new St.Icon({
            gicon: Gio.icon_new_for_string(`${this.directory}/icons/hicolor/scalable/actions/theme-my-gnome-symbolic.svg`),
            style_class: 'system-status-icon',
        }));
        const menu = button.menu as PopupMenu.PopupMenu;
        menu.addAction(_('Switch Profile…'), () => this.afterClosing(() => this.switcher.showSwitcher()));
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        menu.addAction(_('Settings'), () => this.afterClosing(this.openPreferences));
        Main.panel.addToStatusArea(UUID, button);
        this.button = button;
    }

    disable(): void {
        if (this.pending)
            GLib.source_remove(this.pending);
        this.pending = 0;
        this.button?.destroy();
        this.button = null;
    }

    /** The menu holds the keyboard until it has closed: the switcher, which takes it next, opens only then. */
    private afterClosing(action: () => void): void {
        if (this.pending)
            GLib.source_remove(this.pending);
        this.pending = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this.pending = 0;
            action();
            return GLib.SOURCE_REMOVE;
        });
    }
}
