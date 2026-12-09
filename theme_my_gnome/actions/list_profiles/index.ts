import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { ProfileEntry } from '../../models/index.js';

/** The saved profiles, by name. */
export class ListProfiles {
    constructor(private readonly configuration: Configuration, private readonly fileSystem: FileSystem) {}

    execute(): ProfileEntry[] {
        const directory = this.configuration.profilesDirectory;
        const entries = [...this.fileSystem.list(directory)].filter(file => file.endsWith('.json')).sort()
            .map(file => new ProfileEntry(this.readName(this.fileSystem.readText(`${directory}/${file}`) ?? '', file.slice(0, -'.json'.length)), `${directory}/${file}`));
        return entries.sort((a, b) => (a.name.toLowerCase() < b.name.toLowerCase() ? -1 : a.name.toLowerCase() > b.name.toLowerCase() ? 1 : 0));
    }

    readName(text: string, fallback: string): string {
        try {
            const name = (JSON.parse(text) as { appearance?: { name?: unknown } })?.appearance?.name;
            return typeof name === 'string' && name ? name : fallback;
        } catch {
            return fallback;
        }
    }
}
