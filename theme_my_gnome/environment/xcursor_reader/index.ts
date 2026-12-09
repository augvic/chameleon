import type { FileSystem } from '../file_system/index.js';

const MAGIC = 'Xcur';
const IMAGE_CHUNK_TYPE = 0xfffd0002;

/** One image of an Xcursor file, its pixels as ARGB words in the file's byte order. */
export interface CursorImage {
    readonly nominalSize: number;
    readonly width: number;
    readonly height: number;
    readonly hotspotX: number;
    readonly hotspotY: number;
    readonly argbPixels: Uint8Array;
}

/** Reads the images in an Xcursor file, for cursor previews and the sizes a theme offers. */
export class XcursorReader {
    constructor(private readonly fileSystem: FileSystem) {}

    read(path: string): CursorImage[] {
        const data = this.fileSystem.readBytes(path);
        if (data === null || data.length < 16 || String.fromCharCode(...data.subarray(0, 4)) !== MAGIC)
            return [];
        const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
        const headerSize = view.getUint32(4, true);
        const entryCount = view.getUint32(12, true);
        const images: CursorImage[] = [];
        for (let index = 0; index < entryCount; index++) {
            const entryOffset = headerSize + index * 12;
            if (entryOffset + 12 > data.length)
                break;
            const chunkType = view.getUint32(entryOffset, true);
            const nominalSize = view.getUint32(entryOffset + 4, true);
            const position = view.getUint32(entryOffset + 8, true);
            if (chunkType === IMAGE_CHUNK_TYPE) {
                const image = this.readImage(data, view, position, nominalSize);
                if (image !== null)
                    images.push(image);
            }
        }
        return images;
    }

    readImage(data: Uint8Array, view: DataView, position: number, nominalSize: number): CursorImage | null {
        if (position + 36 > data.length)
            return null;
        const width = view.getUint32(position + 16, true);
        const height = view.getUint32(position + 20, true);
        const hotspotX = view.getUint32(position + 24, true);
        const hotspotY = view.getUint32(position + 28, true);
        const pixelStart = position + 36;
        const pixelEnd = pixelStart + width * height * 4;
        if (width > 1024 || height > 1024 || pixelEnd > data.length)
            return null;
        return { nominalSize, width, height, hotspotX, hotspotY, argbPixels: data.slice(pixelStart, pixelEnd) };
    }

    nominalSizes(path: string): number[] {
        return [...new Set(this.read(path).map(image => image.nominalSize))].sort((a, b) => a - b);
    }

    /** The image nearest the size asked for; the larger one wins a tie. */
    bestImage(path: string, size: number): CursorImage | null {
        const images = this.read(path);
        if (images.length === 0)
            return null;
        return images.reduce((best, image) => {
            const gap = Math.abs(image.nominalSize - size);
            const bestGap = Math.abs(best.nominalSize - size);
            return gap < bestGap || (gap === bestGap && image.nominalSize > best.nominalSize) ? image : best;
        });
    }
}
