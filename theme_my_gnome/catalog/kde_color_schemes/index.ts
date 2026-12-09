import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniSections } from '../../environment/index.js';
import type { Sorting } from '../sorting/index.js';

/** Names of the schemes Theme My GNOME (and Chameleon before it) generate: never offered as schemes of their own. */
const GENERATED_PREFIXES = ['ThemeMyGnome', 'Chameleon'];

/** Installed KDE color schemes (.colors files). */
export class KdeColorSchemes {
    constructor(private readonly configuration: Configuration, private readonly fileSystem: FileSystem, private readonly sorting: Sorting) {}

    roots(): string[] {
        const c = this.configuration;
        return [c.join(c.dataHome, 'color-schemes'), ...c.dataDirs.map(directory => c.join(directory, 'color-schemes'))];
    }

    available(): string[] {
        const names = new Set<string>();
        for (const root of this.roots())
            for (const file of this.fileSystem.list(root))
                if (file.endsWith('.colors') && file.length > '.colors'.length) {
                    const name = file.slice(0, -'.colors'.length);
                    if (!GENERATED_PREFIXES.some(prefix => name.startsWith(prefix)))
                        names.add(name);
                }
        return this.sorting.byLowercase(this.sorting.plain([...names]), name => name);
    }

    read(name: string): IniSections {
        const path = this.find(name);
        const sections: IniSections = {};
        if (path === null)
            return sections;
        let current = '';
        for (const line of (this.fileSystem.readText(path) ?? '').split(/\r\n|\r|\n/)) {
            const stripped = line.trim();
            if (stripped.startsWith('[') && stripped.endsWith(']')) {
                current = stripped.slice(1, -1);
            } else if (stripped.includes('=') && !stripped.startsWith('#')) {
                const separator = stripped.indexOf('=');
                (sections[current] ??= {})[stripped.slice(0, separator).trim()] = stripped.slice(separator + 1).trim();
            }
        }
        return sections;
    }

    isDark(name: string): boolean {
        const background = this.read(name)['Colors:Window']?.['BackgroundNormal'] ?? '';
        const channels = background.split(',').slice(0, 3).filter(channel => /^\d+$/.test(channel.trim())).map(channel => Number.parseInt(channel, 10));
        if (channels.length !== 3)
            return name.toLowerCase().includes('dark');
        return 0.299 * channels[0]! + 0.587 * channels[1]! + 0.114 * channels[2]! < 128;
    }

    find(name: string): string | null {
        return this.roots().map(root => `${root}/${name}.colors`).find(path => this.fileSystem.isFile(path)) ?? null;
    }
}
