import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

/** Signals and calls on the session bus, made directly (no gdbus or systemctl process) and never waited on. */
export interface SessionMessages {
    emitSignal(path: string, interfaceName: string, signal: string, parameters: GLib.Variant | null): void;
    /** Restarts a user service if it runs, as `systemctl --user try-restart`, in the background. */
    tryRestartUnit(unit: string): void;
    /** Starts a D-Bus service if it is not running, as its first caller would, in the background. */
    startService(name: string): void;
    /** Variables apps started from now on by systemd or D-Bus see, as `systemctl --user set-environment` does. */
    setEnvironment(variables: Readonly<Record<string, string>>): void;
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

    startService(name: string): void {
        Gio.DBus.session.call(
            'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'StartServiceByName',
            new GLib.Variant('(su)', [name, 0]), null, Gio.DBusCallFlags.NONE, -1, null, null);
    }

    setEnvironment(variables: Readonly<Record<string, string>>): void {
        const assignments = Object.entries(variables).map(([key, value]) => `${key}=${value}`);
        Gio.DBus.session.call(
            'org.freedesktop.systemd1', '/org/freedesktop/systemd1', 'org.freedesktop.systemd1.Manager', 'SetEnvironment',
            new GLib.Variant('(as)', [assignments]), null, Gio.DBusCallFlags.NONE, -1, null, null);
        Gio.DBus.session.call(
            'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'UpdateActivationEnvironment',
            new GLib.Variant('(a{ss})', [variables]), null, Gio.DBusCallFlags.NONE, -1, null, null);
    }
}
