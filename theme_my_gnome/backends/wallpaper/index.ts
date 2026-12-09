import type { SettingsStore } from '../../environment/index.js';
import type { Appearance } from '../../models/index.js';
import type { Backend } from '../backend/index.js';
import { GnomeWallpaper } from './gnome_wallpaper/index.js';

/** GNOME's desktop and lock screen backgrounds. */
export class Wallpaper implements Backend {
    readonly key = 'wallpaper';
    readonly label = 'Wallpaper and lock screen';
    readonly description = "GNOME's desktop and lock screen backgrounds.";
    private readonly gnome: GnomeWallpaper;

    constructor(gsettings: SettingsStore) {
        this.gnome = new GnomeWallpaper(gsettings);
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        return this.gnome.snapshot();
    }

    restoreSettings(values: Readonly<Record<string, string>>): void {
        this.gnome.restore(values);
    }

    apply(appearance: Appearance): void {
        const wallpaper = appearance.wallpaper;
        if (wallpaper.desktop)
            this.gnome.apply(wallpaper.desktop, wallpaper.lockScreen || wallpaper.desktop, wallpaper.fit);
    }
}

export { GnomeWallpaper } from './gnome_wallpaper/index.js';
