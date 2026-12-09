import type { IconThemes } from '../../../catalog/index.js';
import type { Configuration } from '../../../configuration/index.js';
import type { FileSystem } from '../../../environment/index.js';

/** Copies GDM made of icon themes, by this extension and by Chameleon. */
const COPY_MARKERS = ['.theme-my-gnome-copy', '.chameleon-copy'];

/** Finds user-only icon and cursor themes, including their parents, for GDM to be given a copy of. */
export class SystemIconTheme {
    private readonly userRoots: readonly string[];

    constructor(configuration: Configuration, private readonly iconThemes: IconThemes, private readonly fileSystem: FileSystem) {
        this.userRoots = [configuration.home, configuration.join(configuration.dataHome, 'icons')];
    }

    foldersToCopy(...themes: string[]): string[] {
        const names = [...new Set(themes.filter(Boolean).flatMap(theme => this.iconThemes.inheritanceChain(theme)))];
        const folders: string[] = [];
        for (const name of names) {
            const locations = this.iconThemes.locations(name);
            const local = locations.filter(location => this.userRoots.some(root => location.startsWith(`${root}/`)));
            if (local.length > 0 && locations.every(location => local.includes(location) || COPY_MARKERS.some(marker => this.fileSystem.isFile(`${location}/${marker}`))))
                folders.push(local[0]!);
        }
        return folders;
    }
}
