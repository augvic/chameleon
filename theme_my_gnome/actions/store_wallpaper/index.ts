import GLib from 'gi://GLib';

import type { Wallpapers } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { SafeError } from '../../errors/index.js';

const IMAGE_SUFFIXES = new Set(['.jpg', '.jpeg', '.png', '.webp', '.jxl', '.svg', '.bmp']);

/** Keeps a picked image where wallpapers belong, so moving or deleting the original never breaks the desktop. */
export class StoreWallpaper {
    private readonly directory: string;

    constructor(configuration: Configuration, private readonly wallpapers: Wallpapers, private readonly fileSystem: FileSystem) {
        this.directory = configuration.wallpapersDirectory;
    }

    execute(source: string): string {
        const file = source.slice(source.lastIndexOf('/') + 1);
        const dot = file.lastIndexOf('.');
        const suffix = dot > 0 ? file.slice(dot) : '';
        if (!IMAGE_SUFFIXES.has(suffix.toLowerCase()) || !this.fileSystem.isFile(source))
            throw new SafeError(`${file} is not an image Theme My GNOME can use as a wallpaper.`);
        if (this.wallpapers.isKnown(source))
            return source;
        let target = `${this.directory}/${file}`;
        const bytes = this.fileSystem.readBytes(source)!;
        const existing = this.fileSystem.readBytes(target);
        if (existing !== null && !this.same(existing, bytes))
            target = `${this.directory}/${file.slice(0, dot)}-${(GLib.compute_checksum_for_bytes(GLib.ChecksumType.SHA1, bytes) ?? '').slice(0, 8)}${suffix}`;
        this.fileSystem.copy(source, target);
        return target;
    }

    same(first: Uint8Array, second: Uint8Array): boolean {
        return first.length === second.length && first.every((byte, index) => byte === second[index]);
    }
}
