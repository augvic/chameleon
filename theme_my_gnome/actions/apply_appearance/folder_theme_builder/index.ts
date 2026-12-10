import GLib from 'gi://GLib';

import type { IconThemes } from '../../../catalog/index.js';
import type { Configuration } from '../../../configuration/index.js';
import type { CommandRunner, FileSystem, IniSections } from '../../../environment/index.js';
import { SafeError } from '../../../errors/index.js';
import type { SvgRecolorer } from '../../../palette/index.js';

export const FOLDER_THEME_PREFIX = 'ThemeMyGnome-Folders';
const FOLDER_PREFIXES = ['folder', 'user-home', 'user-desktop', 'user-bookmarks', 'inode-directory', 'network-workgroup'];
/** Part of the theme's name: a theme made the way an older version made it gets a new name, and apps switch to it. */
const FORMAT = 3;

/**
 * Generates a small icon theme that inherits the chosen one and overrides its folder icons, recolored, and the
 * symbolic icons of a theme that KDE cannot recolor (Adwaita's), made so it can: KDE and Qt apps draw symbolic icons
 * in the scheme's text color, light or dark, as GTK does.
 */
export class FolderThemeBuilder {
    private readonly directory: string;

    constructor(
        configuration: Configuration,
        private readonly iconThemes: IconThemes,
        private readonly svgRecolorer: SvgRecolorer,
        private readonly commandRunner: CommandRunner,
        private readonly fileSystem: FileSystem,
    ) {
        this.directory = configuration.join(configuration.dataHome, 'icons');
    }

    build(baseTheme: string, color: string): string {
        if (baseTheme.startsWith(FOLDER_THEME_PREFIX) || this.iconThemes.generatedBase(baseTheme))
            throw new SafeError('Choose a regular icon theme as the base for folder colors.');
        // The NUL separator is part of the hash, as in Chameleon, so the hash is taken over bytes.
        const digest = (GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256, new TextEncoder().encode(`${baseTheme}\0${color}\0${FORMAT}`)) ?? '').slice(0, 16);
        const name = `${FOLDER_THEME_PREFIX}-${digest}`;
        const target = `${this.directory}/${name}`;
        if (this.matches(target, baseTheme, color))
            return name;
        // The previous theme may still be in use. Publish the new one only once its files and index are ready.
        const staging = this.fileSystem.makeTemporaryDirectory(`${this.directory}/.theme-my-gnome-XXXXXX`);
        try {
            const theme = `${staging}/${name}`;
            this.fileSystem.makeDirectories(theme);
            this.buildTheme(theme, baseTheme, color);
            try {
                this.fileSystem.rename(theme, target);
            } catch (error) {
                if (!this.matches(target, baseTheme, color))
                    throw new SafeError(`Could not publish the folder colors for '${baseTheme}': ${error instanceof Error ? error.message : String(error)}.`);
            }
        } finally {
            this.fileSystem.removeTree(staging);
        }
        return name;
    }

    buildTheme(theme: string, baseTheme: string, color: string): void {
        const sections: IniSections = {};
        const scaledDirectories = new Set<string>();
        const written = new Set<string>();
        for (const themeName of this.iconThemes.inheritanceChain(baseTheme)) {
            if (themeName === 'hicolor')
                continue;
            for (const location of this.iconThemes.locations(themeName))
                this.copyThemeFolders(location, theme, color, sections, scaledDirectories, written);
        }
        // A theme without SVG folders still gets its symbolic icons made recolorable.
        for (const themeName of this.iconThemes.inheritanceChain(baseTheme)) {
            if (themeName === 'hicolor')
                continue;
            for (const location of this.iconThemes.locations(themeName))
                this.copySymbolicIcons(location, theme, sections, scaledDirectories, written);
        }
        if (written.size === 0)
            throw new SafeError(`The icon theme '${baseTheme}' has no SVG folder icons that can be recolored.`);
        this.writeIndex(theme, baseTheme, color, sections, scaledDirectories);
        this.commandRunner.run(['gtk-update-icon-cache', '-f', '-t', theme]);
    }

    matches(theme: string, baseTheme: string, color: string): boolean {
        const index = this.iconThemes.readIndex(theme)?.['Icon Theme'];
        return index !== undefined && index['X-Theme-My-Gnome-Base'] === baseTheme && index['X-Theme-My-Gnome-Color'] === color;
    }

    copyThemeFolders(location: string, theme: string, color: string, sections: IniSections, scaledDirectories: Set<string>, written: Set<string>): void {
        const index = this.iconThemes.readIndex(location);
        if (index === null)
            return;
        const iconTheme = index['Icon Theme'] ?? {};
        const directories = this.themeDirectories(iconTheme);
        for (const directory of directories) {
            if (index[directory] === undefined || index[directory]!['Context'] !== 'Places')
                continue;
            for (const file of [...this.fileSystem.list(`${location}/${directory}`)].filter(name => name.endsWith('.svg')).sort()) {
                const relative = `${directory}/${file}`;
                if (written.has(relative) || !this.isFolderIcon(file))
                    continue;
                const svg = this.fileSystem.readText(`${location}/${directory}/${file}`);
                if (svg === null)
                    continue;
                this.fileSystem.writeText(`${theme}/${directory}/${file}`, this.svgRecolorer.recolor(svg, color));
                written.add(relative);
                sections[directory] = { ...index[directory] };
                if (this.isScaledDirectory(iconTheme, directory))
                    scaledDirectories.add(directory);
            }
        }
    }

    /** The symbolic icons of a theme that does not follow KDE's color scheme, made so they do. */
    copySymbolicIcons(location: string, theme: string, sections: IniSections, scaledDirectories: Set<string>, written: Set<string>): void {
        const index = this.iconThemes.readIndex(location);
        const iconTheme = index?.['Icon Theme'];
        if (index === null || iconTheme === undefined || (iconTheme['FollowsColorScheme'] ?? '').toLowerCase() === 'true')
            return;
        const directories = this.themeDirectories(iconTheme);
        for (const directory of directories) {
            if (index[directory] === undefined)
                continue;
            for (const file of [...this.fileSystem.list(`${location}/${directory}`)].filter(name => name.endsWith('-symbolic.svg')).sort()) {
                const relative = `${directory}/${file}`;
                if (written.has(relative))
                    continue;
                const svg = this.fileSystem.readText(`${location}/${directory}/${file}`);
                const recolorable = svg === null ? null : this.svgRecolorer.followingColorScheme(svg);
                if (recolorable === null)
                    continue;
                this.fileSystem.writeText(`${theme}/${directory}/${file}`, recolorable);
                written.add(relative);
                sections[directory] = { ...index[directory] };
                if (this.isScaledDirectory(iconTheme, directory))
                    scaledDirectories.add(directory);
            }
        }
    }

    isFolderIcon(fileName: string): boolean {
        return FOLDER_PREFIXES.some(prefix => fileName.startsWith(prefix));
    }

    themeDirectories(iconTheme: Record<string, string>): string[] {
        return `${iconTheme['Directories'] ?? ''},${iconTheme['ScaledDirectories'] ?? ''}`.split(',').map(entry => entry.trim()).filter(Boolean);
    }

    isScaledDirectory(iconTheme: Record<string, string>, directory: string): boolean {
        return (iconTheme['ScaledDirectories'] ?? '').split(',').map(entry => entry.trim()).includes(directory);
    }

    /** The index, written as Python's configparser wrote it, so the theme reads the same as Chameleon's did. */
    writeIndex(theme: string, baseTheme: string, color: string, sections: IniSections, scaledDirectories: ReadonlySet<string>): void {
        const name = theme.slice(theme.lastIndexOf('/') + 1);
        const all: IniSections = {
            'Icon Theme': {
                Name: name,
                Comment: `${baseTheme} with folders recolored by Theme My GNOME`,
                Inherits: `${baseTheme},hicolor`,
                Directories: Object.keys(sections).filter(directory => !scaledDirectories.has(directory)).sort().join(','),
                ScaledDirectories: [...scaledDirectories].filter(directory => sections[directory] !== undefined).sort().join(','),
                // KDE's icon loader paints this theme's icons, and those it inherits, in the scheme's text color.
                FollowsColorScheme: 'true',
                'X-Theme-My-Gnome-Base': baseTheme,
                'X-Theme-My-Gnome-Color': color,
            },
        };
        for (const directory of Object.keys(sections).sort())
            all[directory] = sections[directory]!;
        const text = Object.entries(all).map(([section, values]) => `[${section}]\n${Object.entries(values).map(([key, value]) => `${key}=${value}\n`).join('')}\n`).join('');
        this.fileSystem.writeText(`${theme}/index.theme`, text);
    }
}
