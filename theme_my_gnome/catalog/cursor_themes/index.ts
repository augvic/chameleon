import type { CursorImage, FileSystem, XcursorReader } from '../../environment/index.js';
import type { ThemeEntry } from '../../models/index.js';
import type { IconThemes } from '../icon_themes/index.js';

const PREVIEW_CURSORS: readonly (readonly string[])[] = [
    ['left_ptr', 'default', 'arrow'],
    ['hand2', 'pointer', 'pointing_hand'],
    ['xterm', 'text', 'ibeam'],
    ['watch', 'wait'],
    ['crosshair', 'cross'],
    ['fleur', 'move', 'size_all'],
];

/** Installed cursor themes, the sizes they offer and pictures of their main cursors. */
export class CursorThemes {
    constructor(private readonly iconThemes: IconThemes, private readonly xcursorReader: XcursorReader, private readonly fileSystem: FileSystem) {}

    available(): ThemeEntry[] {
        return this.iconThemes.allEntries().filter(entry => entry.supports('cursors'));
    }

    cursorFile(theme: string, names: readonly string[]): string | null {
        for (const themeName of this.iconThemes.inheritanceChain(theme))
            for (const location of this.iconThemes.locations(themeName))
                for (const name of names) {
                    const candidate = `${location}/cursors/${name}`;
                    if (this.fileSystem.exists(candidate))
                        return candidate;
                }
        return null;
    }

    sizes(theme: string): number[] {
        const path = this.cursorFile(theme, PREVIEW_CURSORS[0]!);
        const sizes = path ? this.xcursorReader.nominalSizes(path) : [];
        return sizes.length > 0 ? sizes : [24, 32, 48, 64];
    }

    /** The theme's arrow, nearest to the size, for a list of themes. */
    pointer(theme: string, size: number): CursorImage | null {
        const path = this.cursorFile(theme, PREVIEW_CURSORS[0]!);
        return path ? this.xcursorReader.bestImage(path, size) : null;
    }

    previewImages(theme: string, size: number): CursorImage[] {
        return PREVIEW_CURSORS.flatMap(names => {
            const path = this.cursorFile(theme, names);
            const image = path ? this.xcursorReader.bestImage(path, size) : null;
            return image ? [image] : [];
        });
    }
}
