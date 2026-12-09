import GLib from 'gi://GLib';

import { DisplayManager } from '../../models/index.js';
import type { FileSystem } from '../file_system/index.js';

const GDM_BACKGROUND_REASON = "GDM draws the login screen with the GNOME Shell theme compiled into system files. Changing its background means "
    + 'rewriting them as root, and every GNOME update puts them back, so it is left alone.';

/** Whether the login screen is GDM, GNOME's own and the only one dressed. */
export class DisplayManagerDetector {
    constructor(private readonly systemRoot: string, private readonly fileSystem: FileSystem) {}

    detect(): DisplayManager {
        const key = this.serviceName();
        if (key === 'gdm')
            return new DisplayManager('gdm', 'GDM (GNOME)', true, false, GDM_BACKGROUND_REASON);
        if (!key)
            return new DisplayManager('', 'Not detected', false, false, 'No login screen service was found.');
        return new DisplayManager(key, key, false, false, "Only GDM, GNOME's login screen, is dressed.");
    }

    serviceName(): string {
        const link = GLib.build_filenamev([this.systemRoot, 'etc/systemd/system/display-manager.service']);
        if (!this.fileSystem.isSymlink(link))
            return '';
        try {
            const target = GLib.file_read_link(link);
            const name = target.slice(target.lastIndexOf('/') + 1);
            return name.endsWith('.service') ? name.slice(0, -'.service'.length) : name;
        } catch {
            return '';
        }
    }
}
