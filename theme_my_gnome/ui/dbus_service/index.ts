import Gio from 'gi://Gio';

import type { Logger } from '../../logger/index.js';
import type { ProfileSwitcher } from '../profile_switcher/index.js';

const OBJECT_PATH = '/io/github/augvic/ThemeMyGnome';
const INTERFACE = `<node>
  <interface name="io.github.augvic.ThemeMyGnome">
    <method name="ApplyProfile"><arg type="s" direction="in" name="path"/></method>
  </interface>
</node>`;

/**
 * What Theme My GNOME's preferences window asks of the Shell, on GNOME Shell's own D-Bus connection: switching to a
 * profile goes through the same dark screen and reopening of apps as the quick switcher.
 */
export class DBusService {
    private exported: Gio.DBusExportedObject | null = null;

    constructor(private readonly switcher: ProfileSwitcher, private readonly logger: Logger) {}

    enable(): void {
        this.exported = Gio.DBusExportedObject.wrapJSObject(INTERFACE, {
            ApplyProfile: (path: string) => {
                this.switcher.switchTo(path).catch(error => this.logger.error(`Could not switch to ${path}`, error));
            },
        });
        this.exported.export(Gio.DBus.session, OBJECT_PATH);
    }

    disable(): void {
        this.exported?.unexport();
        this.exported = null;
    }
}
