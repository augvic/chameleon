import type { FileSystem } from '../file_system/index.js';

/**
 * The GNOME Shell extensions installed, for the user or for everyone, read from their folders: the preferences window
 * runs outside the Shell and cannot ask it.
 */
export class InstalledExtensions {
    constructor(private readonly dataDirectories: readonly string[], private readonly fileSystem: FileSystem) {}

    isInstalled(uuid: string): boolean {
        return this.dataDirectories.some(directory => this.fileSystem.isFile(`${directory}/gnome-shell/extensions/${uuid}/metadata.json`));
    }
}
