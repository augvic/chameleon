import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

/** Signals and calls on the session bus, made directly (no gdbus or systemctl process) and never waited on. */
export interface SessionMessages {
    emitSignal(path: string, interfaceName: string, signal: string, parameters: GLib.Variant | null): void;
    /** Restarts a user service if it runs, as `systemctl --user try-restart`, in the background. */
    tryRestartUnit(unit: string): void;
}

export class SessionBus implements SessionMessages {
    emitSignal(path: string, interfaceName: string, signal: string, parameters: GLib.Variant | null): void {
        try {
            Gio.DBus.session.emit_signal(null, path, interfaceName, signal, parameters);
        } catch {
            // Nobody to tell: the session bus is gone.
        }
    }

    tryRestartUnit(unit: string): void {
        Gio.DBus.session.call(
            'org.freedesktop.systemd1', '/org/freedesktop/systemd1', 'org.freedesktop.systemd1.Manager', 'TryRestartUnit',
            new GLib.Variant('(ss)', [unit, 'replace']), null, Gio.DBusCallFlags.NONE, -1, null, null);
    }
}
