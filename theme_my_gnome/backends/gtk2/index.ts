import type { GtkThemes } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { Backend } from '../backend/index.js';

/** ~/.gtkrc-2.0, read by legacy GTK 2 applications. */
export class Gtk2 implements Backend {
    readonly key = 'gtk2';
    readonly label = 'GTK 2';
    readonly description = '~/.gtkrc-2.0, read by legacy GTK 2 applications.';
    private readonly path: string;

    constructor(configuration: Configuration, private readonly gtkThemes: GtkThemes, private readonly fontFormatter: FontFormatter, private readonly fileSystem: FileSystem) {
        this.path = configuration.join(configuration.home, '.gtkrc-2.0');
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [this.path];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        const fonts = appearance.fonts;
        const values = new Map<string, string>([
            ['gtk-font-name', `"${this.fontFormatter.gtk(fonts.interface)}"`],
            ['gtk-cursor-theme-size', String(appearance.cursors.size)],
            ['gtk-xft-antialias', fonts.antialiasing === 'none' ? '0' : '1'],
            ['gtk-xft-hinting', fonts.hinting === 'none' ? '0' : '1'],
            ['gtk-xft-hintstyle', `"${this.fontFormatter.hintStyle(fonts.hinting)}"`],
            ['gtk-xft-rgba', `"${this.fontFormatter.xftRgba(fonts.antialiasing)}"`],
        ]);
        const entry = this.gtkThemes.find(toolkits.gtkTheme);
        if (entry?.supports('gtk-2.0'))
            values.set('gtk-theme-name', `"${entry.name}"`);
        if (appearance.icons.theme)
            values.set('gtk-icon-theme-name', `"${appearance.icons.theme}"`);
        if (appearance.cursors.theme)
            values.set('gtk-cursor-theme-name', `"${appearance.cursors.theme}"`);
        this.write(values);
    }

    write(values: Map<string, string>): void {
        const existing = this.fileSystem.readText(this.path);
        const lines = existing ? existing.split(/\r\n|\r|\n/) : [];
        if (lines.length > 0 && lines[lines.length - 1] === '')
            lines.pop();
        const output = lines.map(line => {
            const key = line.split('=')[0]!.trim();
            if (!values.has(key))
                return line;
            const value = values.get(key)!;
            values.delete(key);
            return `${key}=${value}`;
        });
        output.push(...[...values].map(([key, value]) => `${key}=${value}`));
        this.fileSystem.writeText(this.path, `${output.join('\n')}\n`);
    }
}
