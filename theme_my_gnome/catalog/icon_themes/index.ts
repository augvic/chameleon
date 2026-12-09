import type { FileSystem, IniEditor, IniSections } from '../../environment/index.js';
import { ThemeEntry } from '../../models/index.js';
import type { Sorting } from '../sorting/index.js';
import type { ThemeDirectories } from '../theme_directories/index.js';

/**
 * The keys that mark an icon theme generated from another one (folders in the accent color), naming its base: the
 * extension's own, and Chameleon's, which it may still find installed.
 */
export const GENERATED_BASE_KEYS = ['X-Theme-My-Gnome-Base', 'X-Chameleon-Base'] as const;

/** Installed icon and cursor themes, read from their index.theme. */
export class IconThemes {
    constructor(
        private readonly themeDirectories: ThemeDirectories,
        private readonly fileSystem: FileSystem,
        private readonly iniEditor: IniEditor,
        private readonly sorting: Sorting,
    ) {}

    allEntries(): ThemeEntry[] {
        const found = new Map<string, ThemeEntry>();
        for (const root of this.themeDirectories.iconRoots()) {
            for (const name of this.sorting.plain(this.fileSystem.list(root))) {
                const candidate = `${root}/${name}`;
                if (found.has(name) || !this.fileSystem.isDirectory(candidate) || name === 'default')
                    continue;
                const capabilities = new Set<string>();
                const theme = this.readIndex(candidate)?.['Icon Theme'];
                if (theme !== undefined && !GENERATED_BASE_KEYS.some(key => key in theme) && (theme['Directories'] ?? '').trim())
                    capabilities.add('icons');
                if (this.fileSystem.isDirectory(`${candidate}/cursors`))
                    capabilities.add('cursors');
                if (capabilities.size > 0)
                    found.set(name, new ThemeEntry(name, candidate, capabilities));
            }
        }
        return this.sorting.byLowercase([...found.values()], entry => entry.name);
    }

    available(): ThemeEntry[] {
        return this.allEntries().filter(entry => entry.supports('icons') && entry.name !== 'hicolor');
    }

    find(name: string): ThemeEntry | null {
        return this.allEntries().find(entry => entry.name === name) ?? null;
    }

    locations(name: string): string[] {
        return this.themeDirectories.iconRoots().map(root => `${root}/${name}`).filter(path => this.fileSystem.isDirectory(path));
    }

    /** The theme a generated one was made from, or "" for an ordinary theme. */
    generatedBase(name: string): string {
        for (const location of this.locations(name)) {
            const theme = this.readIndex(location)?.['Icon Theme'];
            if (theme !== undefined)
                return GENERATED_BASE_KEYS.map(key => theme[key]).find(value => value !== undefined) ?? '';
        }
        return '';
    }

    readIndex(themePath: string): IniSections | null {
        const index = `${themePath}/index.theme`;
        return this.fileSystem.isFile(index) ? this.iniEditor.read(index) : null;
    }

    parents(name: string): string[] {
        for (const location of this.locations(name)) {
            const inherits = this.readIndex(location)?.['Icon Theme']?.['Inherits'];
            if (inherits !== undefined)
                return inherits.split(',').map(parent => parent.trim()).filter(Boolean);
        }
        return [];
    }

    inheritanceChain(name: string, limit = 6): string[] {
        const chain: string[] = [];
        const queue = [name];
        while (queue.length > 0 && chain.length < limit) {
            const current = queue.shift()!;
            if (chain.includes(current))
                continue;
            chain.push(current);
            queue.push(...this.parents(current));
        }
        if (!chain.includes('hicolor'))
            chain.push('hicolor');
        return chain;
    }
}
