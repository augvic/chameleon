/** One app window as GNOME Shell reports it: whose it is (its desktop entry id), and where. */
export interface OpenWindow {
    readonly app: string;
    readonly pid: number;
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
