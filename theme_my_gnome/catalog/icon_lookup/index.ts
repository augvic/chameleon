import type { FileSystem } from '../../environment/index.js';
import type { IconThemes } from '../icon_themes/index.js';

const EXTENSIONS = ['.svg', '.png', '.xpm'];

/** Finds an icon's file in a theme, following what it inherits, at the size nearest the one asked for. */
export class IconLookup {
    private readonly cache = new Map<string, string | null>();

    constructor(private readonly iconThemes: IconThemes, private readonly fileSystem: FileSystem) {}

    find(theme: string, names: readonly string[], size = 48): string | null {
        const key = `${theme}\n${names.join('|')}\n${size}`;
        if (!this.cache.has(key))
            this.cache.set(key, this.search(theme, names, size));
        return this.cache.get(key)!;
    }

    search(theme: string, names: readonly string[], size: number): string | null {
        for (const themeName of this.iconThemes.inheritanceChain(theme)) {
            for (const location of this.iconThemes.locations(themeName)) {
                const match = this.searchLocation(location, names, size);
                if (match !== null)
                    return match;
            }
        }
        return null;
    }

    searchLocation(location: string, names: readonly string[], size: number): string | null {
        const index = this.iconThemes.readIndex(location);
        if (index === null)
            return null;
        const directories = (index['Icon Theme']?.['Directories'] ?? '').split(',').map(entry => entry.trim()).filter(Boolean);
        const ranked = directories
            .map((directory, order) => ({ directory, order, distance: this.distance(index[directory]?.['Size'] ?? '0', size) }))
            .sort((a, b) => a.distance - b.distance || a.order - b.order)
            .map(entry => entry.directory);
        for (const name of names)
            for (const directory of ranked)
                for (const extension of EXTENSIONS) {
                    const candidate = `${location}/${directory}/${name}${extension}`;
                    if (this.fileSystem.isFile(candidate))
                        return candidate;
                }
        return null;
    }

    distance(rawSize: string, size: number): number {
        return /^[+-]?\d+$/.test(rawSize.trim()) ? Math.abs(Number.parseInt(rawSize, 10) - size) : 10_000;
    }

    clear(): void {
        this.cache.clear();
    }
}
