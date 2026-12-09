import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { Sorting } from '../sorting/index.js';

const IMAGE_SUFFIXES = new Set(['.jpg', '.jpeg', '.png', '.webp', '.jxl', '.svg', '.bmp']);
const MAXIMUM_DEPTH = 3;
const MAXIMUM_IMAGES = 300;

/** Images already on the system that make good wallpapers: the user's and the distribution's backgrounds. */
export class Wallpapers {
    readonly roots: readonly string[];

    constructor(configuration: Configuration, private readonly fileSystem: FileSystem, private readonly sorting: Sorting) {
        this.roots = [configuration.join(configuration.dataHome, 'backgrounds'), ...configuration.dataDirs.map(directory => configuration.join(directory, 'backgrounds'))];
    }

    available(): string[] {
        const found: string[] = [];
        const seen = new Set<string>();
        for (const root of this.roots) {
            for (const image of this.imagesIn(root, 0)) {
                const resolved = this.fileSystem.realPath(image);
                if (!seen.has(resolved)) {
                    seen.add(resolved);
                    found.push(image);
                }
                if (found.length >= MAXIMUM_IMAGES)
                    return found;
            }
        }
        return found;
    }

    imagesIn(directory: string, depth: number): string[] {
        if (depth > MAXIMUM_DEPTH || !this.fileSystem.isDirectory(directory))
            return [];
        const images: string[] = [];
        for (const name of this.sorting.plain(this.fileSystem.list(directory))) {
            const entry = `${directory}/${name}`;
            if (this.fileSystem.isDirectory(entry))
                images.push(...this.imagesIn(entry, depth + 1));
            else if (IMAGE_SUFFIXES.has(this.suffix(name)))
                images.push(entry);
        }
        return images;
    }

    isKnown(path: string): boolean {
        return this.roots.some(root => path.startsWith(`${root}/`));
    }

    suffix(name: string): string {
        const dot = name.lastIndexOf('.');
        return dot > 0 ? name.slice(dot).toLowerCase() : '';
    }
}
