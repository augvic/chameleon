import GLib from 'gi://GLib';

import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniEditor } from '../../environment/index.js';
import type { DesktopEntry } from '../../models/index.js';

/**
 * Finds the .desktop file of an app from the name the desktop gives it: a desktop entry id, or a window class, which
 * usually is the entry's name or its StartupWMClass.
 */
export class DesktopEntries {
    private readonly roots: string[];

    constructor(configuration: Configuration, private readonly iniEditor: IniEditor, private readonly fileSystem: FileSystem) {
        this.roots = [configuration.dataHome, ...configuration.dataDirs].map(directory => `${directory}/applications`);
    }

    find(app: string): DesktopEntry | null {
        const stem = app.endsWith('.desktop') ? app.slice(0, -'.desktop'.length) : app;
        for (const root of this.roots) {
            const entry = this.read(`${root}/${stem}.desktop`);
            if (entry !== null)
                return entry;
        }
        const folded = stem.toLowerCase();
        for (const root of this.roots) {
            for (const file of [...this.fileSystem.list(root)].filter(name => name.endsWith('.desktop')).sort()) {
                const path = `${root}/${file}`;
                const name = file.slice(0, -'.desktop'.length).toLowerCase();
                const entry = this.read(path);
                if (entry === null)
                    continue;
                if (name === folded || name.slice(name.lastIndexOf('.') + 1) === folded || (this.section(path)['StartupWMClass'] ?? '').toLowerCase() === folded)
                    return entry;
            }
        }
        return null;
    }

    /** The entry whose command runs this program, for an app known only by its process (a service of its own). */
    findByProgram(program: string): DesktopEntry | null {
        const name = program.slice(program.lastIndexOf('/') + 1);
        if (!name)
            return null;
        for (const root of this.roots)
            for (const file of [...this.fileSystem.list(root)].filter(file => file.endsWith('.desktop')).sort()) {
                const entry = this.read(`${root}/${file}`);
                const command = entry?.command[0] ?? '';
                if (entry !== null && command.slice(command.lastIndexOf('/') + 1) === name)
                    return entry;
            }
        return null;
    }

    section(path: string): Readonly<Record<string, string>> {
        return this.iniEditor.read(path)['Desktop Entry'] ?? {};
    }

    read(path: string): DesktopEntry | null {
        if (!this.fileSystem.isFile(path))
            return null;
        const section = this.section(path);
        if ((section['Type'] ?? 'Application') !== 'Application' || !section['Exec'])
            return null;
        let words: string[];
        try {
            words = GLib.shell_parse_argv(section['Exec'])[1] ?? [];
        } catch {
            return null;
        }
        const file = path.slice(path.lastIndexOf('/') + 1);
        return {
            identifier: file,
            path,
            name: section['Name'] ?? file.slice(0, -'.desktop'.length),
            // Field codes (%f, %U, ...) stand for files and URLs a menu would pass; a reopened app gets none.
            command: words.filter(word => !word.startsWith('%')),
            categories: (section['Categories'] ?? '').split(';').filter(Boolean),
            terminal: (section['Terminal'] ?? 'false').trim().toLowerCase() === 'true',
        };
    }
}
