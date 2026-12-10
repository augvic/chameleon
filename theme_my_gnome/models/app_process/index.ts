/**
 * A process the desktop started as an app: app is the app id its systemd unit names (a desktop entry id, as GNOME and
 * Flatpak launch apps), command its own command line, and dbusActivated true when D-Bus started it on demand (D-Bus
 * starts it again when it is next needed). service is the user service it runs as when systemd runs the app itself
 * (gnome-software.service), started at login rather than by a menu or D-Bus; '' otherwise.
 */
export interface AppProcess {
    readonly pid: number;
    readonly app: string;
    readonly command: readonly string[];
    readonly dbusActivated: boolean;
    readonly service: string;
}
