import type { FileSystem } from '../../environment/index.js';
import { ThemeEntry } from '../../models/index.js';
import type { Sorting } from '../sorting/index.js';
import type { ThemeDirectories } from '../theme_directories/index.js';

const TOOLKIT_FOLDERS = ['gtk-2.0', 'gtk-3.0', 'gtk-4.0'];
// Only what GTK 3 itself can load by name; its dark Adwaita is "Adwaita" plus gtk-application-prefer-dark-theme.
const BUILTIN_THEMES = ['Adwaita', 'HighContrast'];
const KEY_BINDING_FILES = new Set(['gtk-keys.css', 'gtkrc-keys', 'gtkrc.hildon']);

/** Installed GTK themes and which GTK versions each one styles. */
export class GtkThemes {
    constructor(private readonly themeDirectories: ThemeDirectories, private readonly fileSystem: FileSystem, private readonly sorting: Sorting) {}

    available(): ThemeEntry[] {
        const found = new Map<string, ThemeEntry>();
        for (const root of this.themeDirectories.themeRoots()) {
            for (const name of this.sorting.plain(this.fileSystem.list(root))) {
                const candidate = `${root}/${name}`;
                if (found.has(name) || !this.fileSystem.isDirectory(candidate))
                    continue;
                const capabilities = new Set(TOOLKIT_FOLDERS.filter(folder => this.stylesToolkit(`${candidate}/${folder}`)));
                if (capabilities.size > 0)
                    found.set(name, new ThemeEntry(name, candidate, capabilities));
            }
        }
        for (const builtin of BUILTIN_THEMES)
            if (!found.has(builtin))
                found.set(builtin, new ThemeEntry(builtin, '/', new Set(['gtk-3.0', 'gtk-4.0', 'builtin'])));
        return this.sorting.byLowercase([...found.values()], entry => entry.name);
    }

    /** Key-binding themes (Emacs, Default) only ship gtk-keys.css and draw nothing. */
    stylesToolkit(folder: string): boolean {
        return this.fileSystem.isDirectory(folder) && this.fileSystem.list(folder).some(name => !KEY_BINDING_FILES.has(name));
    }

    find(name: string): ThemeEntry | null {
        return this.available().find(entry => entry.name === name) ?? null;
    }
}
