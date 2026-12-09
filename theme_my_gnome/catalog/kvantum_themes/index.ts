import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { Sorting } from '../sorting/index.js';

export const KVANTUM_STYLE_PLUGINS = [
    '/usr/lib/qt6/plugins/styles/libkvantum.so',
    '/usr/lib64/qt6/plugins/styles/libkvantum.so',
    '/usr/lib/x86_64-linux-gnu/qt6/plugins/styles/libkvantum.so',
];

/** Installed Kvantum themes. Each ships a KDE color scheme of the same name. */
export class KvantumThemes {
    constructor(
        private readonly configuration: Configuration,
        private readonly fileSystem: FileSystem,
        private readonly sorting: Sorting,
        private readonly stylePlugins: readonly string[] = KVANTUM_STYLE_PLUGINS,
    ) {}

    roots(): string[] {
        const c = this.configuration;
        return [c.join(c.configHome, 'Kvantum'), ...c.dataDirs.map(directory => c.join(directory, 'Kvantum'))].filter(root => this.fileSystem.isDirectory(root));
    }

    available(): string[] {
        const names = new Set<string>();
        for (const root of this.roots())
            for (const name of this.fileSystem.list(root))
                if (this.fileSystem.isDirectory(`${root}/${name}`) && this.fileSystem.list(`${root}/${name}`).some(file => file.endsWith('.kvconfig')))
                    names.add(name);
        return this.sorting.byLowercase(this.sorting.plain([...names]), name => name);
    }

    /** The folder of an installed theme: the first root that has it, so the user's own copy wins. */
    find(name: string): string | null {
        return this.roots().map(root => `${root}/${name}`).find(folder => this.fileSystem.isFile(`${folder}/${name}.kvconfig`)) ?? null;
    }

    styleInstalled(): boolean {
        return this.stylePlugins.some(plugin => this.fileSystem.exists(plugin));
    }
}
