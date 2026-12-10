/** The GNOME Shell service that hosts extension preferences windows. */
export const EXTENSION_PREFERENCES_APP = 'org.gnome.Shell.Extensions';

export function isExtensionPreferencesApp(app: string): boolean {
    return app === EXTENSION_PREFERENCES_APP || app === `${EXTENSION_PREFERENCES_APP}.desktop`;
}

/** One app window as GNOME Shell reports it: whose it is (its desktop entry id), and where. */
export interface OpenWindow {
    readonly app: string;
    readonly pid: number;
    /** The window's title, where the Shell gives it. */
    readonly title?: string;
    /** The extension that opened this preferences dialog, if its request was seen by the Shell. */
    readonly extensionUuid?: string;
    readonly x: number;
    readonly y: number;
    readonly width: number;
    readonly height: number;
    /** The index of its workspace, or -1. */
    readonly workspace: number;
    readonly maximized: boolean;
    readonly fullscreen: boolean;
    readonly minimized: boolean;
}
