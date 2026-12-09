import type { FileSystem } from '../file_system/index.js';

export const MANAGED_MARKER = 'theme-my-gnome';
/** The marker Chameleon used: its blocks are taken out when a file is written, so none is left behind twice. */
export const LEGACY_MARKERS = ['chameleon'];

/** Owns one marked region inside a file the user may also edit by hand. */
export class ManagedBlock {
    constructor(private readonly fileSystem: FileSystem, private readonly marker = MANAGED_MARKER, private readonly legacyMarkers: readonly string[] = LEGACY_MARKERS) {}

    write(path: string, content: string, commentPrefix = '#', commentSuffix = '', atTop = false): void {
        const [start, end] = this.delimiters(this.marker, commentPrefix, commentSuffix);
        const remainder = this.withoutBlocks(this.fileSystem.readText(path) ?? '', commentPrefix, commentSuffix).replace(/^\n+|\n+$/g, '');
        const block = `${start}\n${content.replace(/\s+$/, '')}\n${end}`;
        let text: string;
        if (!remainder)
            text = block;
        else if (atTop)
            text = this.afterImports(remainder, block);
        else
            text = `${remainder}\n\n${block}`;
        this.fileSystem.writeText(path, `${text}\n`);
    }

    /** CSS ignores @import rules that come after other rules, so a top block goes below the file's own imports. */
    afterImports(remainder: string, block: string): string {
        const lines = remainder.split('\n');
        let index = 0;
        while (index < lines.length && (lines[index]!.trim().startsWith('@import') || !lines[index]!.trim()))
            index++;
        const head = lines.slice(0, index).join('\n').replace(/^\n+|\n+$/g, '');
        const tail = lines.slice(index).join('\n').replace(/^\n+|\n+$/g, '');
        return [head, block, tail].filter(Boolean).join('\n\n');
    }

    remove(path: string, commentPrefix = '#', commentSuffix = ''): void {
        const existing = this.fileSystem.readText(path);
        if (existing === null)
            return;
        const text = this.withoutBlocks(existing, commentPrefix, commentSuffix).replace(/^\n+|\n+$/g, '');
        this.fileSystem.writeText(path, text ? `${text}\n` : '');
    }

    withoutBlocks(text: string, commentPrefix: string, commentSuffix: string): string {
        return [this.marker, ...this.legacyMarkers].reduce((current, marker) => {
            const [start, end] = this.delimiters(marker, commentPrefix, commentSuffix);
            return this.stripBlock(current, start, end);
        }, text);
    }

    stripBlock(text: string, start: string, end: string): string {
        const begin = text.indexOf(start);
        if (begin < 0)
            return text;
        const finish = text.indexOf(end, begin);
        if (finish < 0)
            return text.slice(0, begin);
        return text.slice(0, begin) + text.slice(finish + end.length);
    }

    private delimiters(marker: string, commentPrefix: string, commentSuffix: string): [string, string] {
        return [`${commentPrefix} >>> ${marker} >>>${commentSuffix}`, `${commentPrefix} <<< ${marker} <<<${commentSuffix}`];
    }
}
