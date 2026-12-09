/** An app's .desktop file: what it is called and how a menu starts it. */
export interface DesktopEntry {
    /** The file name, such as org.gnome.Nautilus.desktop. */
    readonly identifier: string;
    readonly path: string;
    readonly name: string;
    /** Its Exec line without field codes, as a menu runs it with no file. */
    readonly command: readonly string[];
    readonly categories: readonly string[];
    readonly terminal: boolean;
}
