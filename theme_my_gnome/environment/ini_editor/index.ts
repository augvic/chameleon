
import type { FileSystem } from '../file_system/index.js';

export type IniSections = Record<string, Record<string, string>>;
/** null removes a key. */
export type IniUpdate = Record<string, string | null>;

/** Line-based INI reading and editing that keeps comments, ordering and unknown keys untouched. */
export class IniEditor {
    constructor(private readonly fileSystem: FileSystem) {}

    read(path: string): IniSections {
        return this.parse(this.fileSystem.readText(path) ?? '');
    }

    parse(text: string): IniSections {
        const sections: IniSections = {};
        let current = '';
        for (const line of this.lines(text)) {
            const stripped = line.trim();
            if (this.isHeader(stripped)) {
                current = stripped.slice(1, -1);
                sections[current] ??= {};
            } else if (this.isEntry(stripped)) {
                const separator = stripped.indexOf('=');
                (sections[current] ??= {})[stripped.slice(0, separator).trim()] = stripped.slice(separator + 1).trim();
            }
        }
        return sections;
    }

    update(path: string, section: string, values: IniUpdate): void {
        this.updateSections(path, { [section]: values });
    }

    /** Writes only when something changed, so watchers of the file are not woken for nothing. */
    updateSections(path: string, sections: Record<string, IniUpdate>): void {
        const text = this.fileSystem.readText(path) ?? '';
        let lines = this.lines(text);
        for (const [section, values] of Object.entries(sections))
            lines = this.updateLines(lines, section, values);
        const output = `${lines.join('\n').replace(/\n+$/, '')}\n`;
        if (output !== text)
            this.fileSystem.writeText(this.fileSystem.isSymlink(path) ? this.fileSystem.realPath(path) : path, output);
    }

    updateLines(lines: readonly string[], section: string, values: IniUpdate): string[] {
        const pending: IniUpdate = { ...values };
        const output: string[] = [];
        let current = '';
        for (const line of lines) {
            const stripped = line.trim();
            if (this.isHeader(stripped)) {
                if (current === section)
                    this.appendPending(output, pending);
                current = stripped.slice(1, -1);
            } else if (current === section && this.isEntry(stripped)) {
                const key = stripped.slice(0, stripped.indexOf('=')).trim();
                if (key in pending) {
                    const replacement = pending[key];
                    delete pending[key];
                    if (replacement !== null && replacement !== undefined)
                        output.push(`${key}=${replacement}`);
                    continue;
                }
            }
            output.push(line);
        }
        if (current === section)
            this.appendPending(output, pending);
        if (Object.values(pending).some(value => value !== null)) {
            if (output.length > 0 && output[output.length - 1]!.trim())
                output.push('');
            output.push(`[${section}]`);
            this.appendPending(output, pending);
        }
        return output;
    }

    isHeader(stripped: string): boolean {
        return stripped.startsWith('[') && stripped.endsWith(']');
    }

    isEntry(stripped: string): boolean {
        return stripped.includes('=') && !stripped.startsWith('#') && !stripped.startsWith(';');
    }

    appendPending(output: string[], pending: IniUpdate): void {
        let insertAt = output.length;
        while (insertAt > 0 && !output[insertAt - 1]!.trim())
            insertAt--;
        const additions = Object.entries(pending).filter(([, value]) => value !== null).map(([key, value]) => `${key}=${value}`);
        output.splice(insertAt, 0, ...additions);
        for (const key of Object.keys(pending))
            delete pending[key];
    }

    /** Lines as Python's splitlines() gives them, so files come out as Chameleon wrote them. */
    lines(text: string): string[] {
        if (!text)
            return [];
        const lines = text.split(/\r\n|\r|\n/);
        if (lines[lines.length - 1] === '')
            lines.pop();
        return lines;
    }
}

