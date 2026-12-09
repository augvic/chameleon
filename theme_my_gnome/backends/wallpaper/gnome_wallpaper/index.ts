import Gio from 'gi://Gio';

import type { SettingsStore } from '../../../environment/index.js';

const FIT_OPTIONS = new Set(['zoom', 'scaled', 'stretched', 'centered', 'wallpaper', 'spanned']);
const SNAPSHOT_KEYS: readonly (readonly [string, string])[] = [
    ['org.gnome.desktop.background', 'picture-uri'],
    ['org.gnome.desktop.background', 'picture-uri-dark'],
    ['org.gnome.desktop.background', 'picture-options'],
    ['org.gnome.desktop.screensaver', 'picture-uri'],
    ['org.gnome.desktop.screensaver', 'picture-options'],
];

/** GNOME keeps the desktop and lock screen backgrounds in GSettings. */
export class GnomeWallpaper {
    constructor(private readonly gsettings: SettingsStore) {}

    snapshot(): Record<string, string> {
        const values: Record<string, string> = {};
        for (const [schema, key] of SNAPSHOT_KEYS) {
            const value = this.gsettings.get(schema, key);
            if (value !== null)
                values[`${schema}/${key}`] = value;
        }
        return values;
    }

    restore(values: Readonly<Record<string, string>>): void {
        for (const [compound, value] of Object.entries(values)) {
            const slash = compound.lastIndexOf('/');
            this.gsettings.setRaw(compound.slice(0, slash), compound.slice(slash + 1), value);
        }
    }

    apply(desktop: string, lockScreen: string, fit: string): void {
        const option = FIT_OPTIONS.has(fit) ? fit : 'zoom';
        const desktopUri = Gio.File.new_for_path(desktop).get_uri();
        // One transaction per schema: GNOME Shell reloads and cross-fades the background on every change it sees.
        this.gsettings.setTogether('org.gnome.desktop.background', { 'picture-uri': desktopUri, 'picture-uri-dark': desktopUri, 'picture-options': option });
        this.gsettings.setTogether('org.gnome.desktop.screensaver', { 'picture-uri': Gio.File.new_for_path(lockScreen).get_uri(), 'picture-options': option });
    }
}
