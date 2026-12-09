import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';

/** The folders GTK, icon and cursor themes are installed in, the user's first. */
export class ThemeDirectories {
    constructor(private readonly configuration: Configuration, private readonly fileSystem: FileSystem) {}

    themeRoots(): string[] {
        const c = this.configuration;
        return this.uniqueExisting([c.join(c.home, '.themes'), c.join(c.dataHome, 'themes'), ...c.dataDirs.map(directory => c.join(directory, 'themes'))]);
    }

    iconRoots(): string[] {
        const c = this.configuration;
        return this.uniqueExisting([
            c.join(c.home, '.icons'), c.join(c.dataHome, 'icons'), ...c.dataDirs.map(directory => c.join(directory, 'icons')), '/usr/share/pixmaps',
        ]);
    }

    uniqueExisting(paths: readonly string[]): string[] {
        return [...new Set(paths)].filter(path => this.fileSystem.isDirectory(path));
    }
}
