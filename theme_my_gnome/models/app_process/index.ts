/**
 * A process the desktop started as an app: app is the app id its systemd unit names (a desktop entry id, as GNOME and
 * Flatpak launch apps), command its own command line, and dbusActivated true when D-Bus started it on demand (D-Bus
 * starts it again when it is next needed).
 */
export interface AppProcess {
    readonly pid: number;
    readonly app: string;
    readonly command: readonly string[];
    readonly dbusActivated: boolean;
}
