import GLib from 'gi://GLib';

import type { IconThemes } from '../../../catalog/index.js';
import type { Configuration } from '../../../configuration/index.js';
import type { CommandRunner, FileSystem, IniSections } from '../../../environment/index.js';
import { SafeError } from '../../../errors/index.js';
import type { SvgRecolorer } from '../../../palette/index.js';

export const FOLDER_THEME_PREFIX = 'ThemeMyGnome-Folders';
const FOLDER_PREFIXES = ['folder', 'user-home', 'user-desktop', 'user-bookmarks', 'inode-directory', 'network-workgroup'];
/** Part of the theme's name: a theme made the way an older version made it gets a new name, and apps switch to it. */
const FORMAT = 7;
/**
 * What a folder is as a file type. KDE apps draw folders with it wherever the theme has it, and a theme may have it
 * only as small pictures (Adwaita, at 16 pixels): Dolphin showed some folders in the base theme's color, blurred.
 */
const DIRECTORY_ICON = 'inode-directory.svg';
/**
 * The themes KDE apps fall back on, and the folders they look a name up in there before taking a shorter one: KDE's
 * places list names Downloads `folder-downloads`, which Adwaita lacks, so the file dialog showed Breeze's for it.
 */
const KDE_FALLBACKS = ['breeze', 'breeze-dark'];
/** KDE's names for the folders freedesktop names otherwise; any other name falls back on a shorter one. */
const KDE_FOLDER_NAMES: Record<string, string> = {
    'folder-downloads': 'folder-download', 'folder-image': 'folder-pictures', 'folder-images': 'folder-pictures',
    'folder-picture': 'folder-pictures', 'folder-video': 'folder-videos', 'folder-sound': 'folder-music',
    'folder-public': 'folder-publicshare', 'folder-desktop': 'user-desktop', 'folder-home': 'user-home',
    'folder-text': 'folder-documents', 'folder-network': 'folder-remote', 'folder-template': 'folder-templates',
};
/** Folders of a color of their own, chosen for that color: left to KDE's theme, not drawn in the folder color. */
const COLORED_FOLDER = /^folder-(black|blue|brown|cyan|green|grey|magenta|orange|red|violet|yellow)(-symbolic)?$/;
const SYMBOLIC = '-symbolic';
/** Where icons of these kinds hold folders: places, and file types for the folder's own. */
const FOLDER_CONTEXTS = ['Places', 'MimeTypes', 'Mimetypes'];
/**
 * The kinds of icon folder KDE's icon loader knows; it skips a folder of any other kind whole. Adwaita keeps the
 * window buttons' icons in a folder of its own kind, UI, so KDE apps fell back on Breeze's for their title bars.
 */
const KDE_CONTEXTS = ['Actions', 'Animations', 'Applications', 'Categories', 'Devices', 'Emblems', 'Emotes', 'FileSystems',
    'International', 'Legacy', 'MimeTypes', 'Places', 'Status', 'StatusIcon'];
/** A generated theme's full name: the prefix and the start of a SHA-256 hash. */
const THEME_NAME = new RegExp(`${FOLDER_THEME_PREFIX}-[0-9a-f]{16}`, 'g');
/** Folders the builder stages a theme in before publishing it, left behind if it was stopped midway. */
const STAGING_PREFIX = '.theme-my-gnome-';

/**
 * Generates a small icon theme that inherits the chosen one and overrides its folder icons, recolored, and the
 * symbolic icons of a theme that KDE cannot recolor (Adwaita's), made so it can: KDE and Qt apps draw symbolic icons
 * in the scheme's text color, light or dark, as GTK does.
 */
export class FolderThemeBuilder {
    private readonly directory: string;
    private readonly backupsDirectory: string;

    constructor(
        configuration: Configuration,
        private readonly iconThemes: IconThemes,
        private readonly svgRecolorer: SvgRecolorer,
        private readonly commandRunner: CommandRunner,
        private readonly fileSystem: FileSystem,
    ) {
        this.directory = configuration.join(configuration.dataHome, 'icons');
        this.backupsDirectory = configuration.backupsDirectory;
    }

    /**
     * Removes the generated themes nothing uses any more: each color and base theme applied made one (some hundred
     * megabytes over time). The themes just made stay, and so does any theme a backup names, so restoring it finds
     * its icons; apps that still show an old one move to the new one as it is applied (GTK's setting, Qt's file).
     */
    removeUnused(keep: Iterable<string>): void {
        const kept = new Set([...keep, ...this.namedInBackups()]);
        for (const name of this.fileSystem.list(this.directory)) {
            const generated = name.startsWith(`${FOLDER_THEME_PREFIX}-`) || name.startsWith(STAGING_PREFIX);
            if (generated && !kept.has(name))
                this.fileSystem.removeTree(`${this.directory}/${name}`);
        }
    }

    /** The generated themes a backup's files and settings name. */
    namedInBackups(): Set<string> {
        const names = new Set<string>();
        const visit = (path: string): void => {
            if (this.fileSystem.isDirectory(path) && !this.fileSystem.isSymlink(path)) {
                for (const name of this.fileSystem.list(path))
                    visit(`${path}/${name}`);
            } else if (this.fileSystem.isFile(path)) {
                for (const match of (this.fileSystem.readText(path) ?? '').matchAll(THEME_NAME))
                    names.add(match[0]);
            }
        };
        visit(this.backupsDirectory);
        return names;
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
        const staging = this.fileSystem.makeTemporaryDirectory(`${this.directory}/${STAGING_PREFIX}XXXXXX`);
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
        // An icon comes from the nearest theme in the chain that has it, as a lookup would find it: Papirus inherits
        // Breeze, and with both one's folders at some sizes, KDE's dialogs showed Breeze's while GTK showed Papirus's.
        const claimed = new Set<string>();
        const chain = this.iconThemes.inheritanceChain(baseTheme).filter(themeName => themeName !== 'hicolor');
        for (const themeName of chain) {
            const own = new Set<string>();
            for (const location of this.iconThemes.locations(themeName))
                this.copyThemeFolders(location, theme, color, sections, scaledDirectories, written, claimed, own);
            own.forEach(file => claimed.add(file));
        }
        this.coverDirectoryIcon(theme, written);
        this.coverKdeFolders(theme, chain, written);
        // A theme without SVG folders still gets its symbolic icons made recolorable.
        for (const themeName of chain) {
            const own = new Set<string>();
            for (const location of this.iconThemes.locations(themeName))
                this.copySymbolicIcons(location, theme, sections, scaledDirectories, written, claimed, own);
            own.forEach(file => claimed.add(file));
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

    copyThemeFolders(location: string, theme: string, color: string, sections: IniSections, scaledDirectories: Set<string>, written: Set<string>,
        claimed: ReadonlySet<string> = new Set(), own: Set<string> = new Set()): void {
        const index = this.iconThemes.readIndex(location);
        if (index === null)
            return;
        const iconTheme = index['Icon Theme'] ?? {};
        const directories = this.themeDirectories(iconTheme);
        for (const directory of directories) {
            if (index[directory] === undefined || !FOLDER_CONTEXTS.includes(index[directory]!['Context'] ?? ''))
                continue;
            for (const file of [...this.fileSystem.list(`${location}/${directory}`)].filter(name => name.endsWith('.svg')).sort()) {
                const relative = `${directory}/${file}`;
                if (written.has(relative) || claimed.has(file) || !this.isFolderIcon(file))
                    continue;
                const svg = this.fileSystem.readText(`${location}/${directory}/${file}`);
                if (svg === null)
                    continue;
                this.fileSystem.writeText(`${theme}/${directory}/${file}`, this.svgRecolorer.recolor(svg, color));
                written.add(relative);
                own.add(file);
                sections[directory] = this.section(index[directory]!);
                if (this.isScaledDirectory(iconTheme, directory))
                    scaledDirectories.add(directory);
            }
        }
    }

    /**
     * Without a folder file type icon of its own to recolor, the theme takes its recolored folder for it, beside each
     * one, so no theme it inherits answers for it with an icon in its own color.
     */
    coverDirectoryIcon(theme: string, written: Set<string>): void {
        if ([...written].some(relative => relative.endsWith(`/${DIRECTORY_ICON}`)))
            return;
        for (const relative of [...written].filter(path => path.endsWith('/folder.svg'))) {
            const directory = relative.slice(0, relative.lastIndexOf('/'));
            const svg = this.fileSystem.readText(`${theme}/${relative}`);
            if (svg === null)
                continue;
            this.fileSystem.writeText(`${theme}/${directory}/${DIRECTORY_ICON}`, svg);
            written.add(`${directory}/${DIRECTORY_ICON}`);
        }
    }

    /**
     * Every folder KDE's fallback theme has and the chosen theme lacks gets the chosen theme's recolored folder that
     * answers for it (its freedesktop name, or a shorter name), beside it: KDE apps would otherwise find it in
     * Breeze before they look for a shorter name here.
     */
    coverKdeFolders(theme: string, chain: readonly string[], written: Set<string>): void {
        const byName = new Map<string, string[]>();
        for (const relative of written) {
            const name = relative.slice(relative.lastIndexOf('/') + 1, -'.svg'.length);
            byName.set(name, [...byName.get(name) ?? [], relative]);
        }
        // A symbolic folder answers only for a symbolic one, and a full-color one for a full-color one.
        const source = (name: string): string | undefined => {
            const suffix = name.endsWith(SYMBOLIC) ? SYMBOLIC : '';
            const plain = name.slice(0, name.length - suffix.length);
            const named = KDE_FOLDER_NAMES[plain];
            if (named !== undefined && byName.has(`${named}${suffix}`))
                return `${named}${suffix}`;
            for (let shorter = plain; shorter.includes('-');) {
                shorter = shorter.slice(0, shorter.lastIndexOf('-'));
                if (byName.has(`${shorter}${suffix}`))
                    return `${shorter}${suffix}`;
            }
            return undefined;
        };
        const names = new Set<string>();
        for (const fallback of KDE_FALLBACKS.filter(name => !chain.includes(name))) {
            for (const location of this.iconThemes.locations(fallback)) {
                const index = this.iconThemes.readIndex(location);
                if (index === null)
                    continue;
                for (const directory of this.themeDirectories(index['Icon Theme'] ?? {})) {
                    if (!FOLDER_CONTEXTS.includes(index[directory]?.['Context'] ?? ''))
                        continue;
                    for (const file of this.fileSystem.list(`${location}/${directory}`)) {
                        const name = file.slice(0, -'.svg'.length);
                        if (file.endsWith('.svg') && this.isFolderIcon(file) && !COLORED_FOLDER.test(name))
                            names.add(name);
                    }
                }
            }
        }
        for (const name of [...names].sort()) {
            const from = byName.has(name) ? undefined : source(name);
            if (from === undefined)
                continue;
            for (const relative of byName.get(from)!) {
                const directory = relative.slice(0, relative.lastIndexOf('/'));
                const svg = this.fileSystem.readText(`${theme}/${relative}`);
                if (svg === null)
                    continue;
                this.fileSystem.writeText(`${theme}/${directory}/${name}.svg`, svg);
                written.add(`${directory}/${name}.svg`);
            }
        }
    }

    /** The symbolic icons of a theme that does not follow KDE's color scheme, made so they do. */
    copySymbolicIcons(location: string, theme: string, sections: IniSections, scaledDirectories: Set<string>, written: Set<string>,
        claimed: ReadonlySet<string> = new Set(), own: Set<string> = new Set()): void {
        const index = this.iconThemes.readIndex(location);
        const iconTheme = index?.['Icon Theme'];
        if (index === null || iconTheme === undefined)
            return;
        // A theme that follows the scheme already is used as it is, and its icons hide those of the themes it inherits.
        const follows = (iconTheme['FollowsColorScheme'] ?? '').toLowerCase() === 'true';
        const directories = this.themeDirectories(iconTheme);
        for (const directory of directories) {
            if (index[directory] === undefined)
                continue;
            for (const file of [...this.fileSystem.list(`${location}/${directory}`)].filter(name => name.endsWith('-symbolic.svg')).sort()) {
                const relative = `${directory}/${file}`;
                if (written.has(relative) || claimed.has(file))
                    continue;
                if (follows) {
                    own.add(file);
                    continue;
                }
                const svg = this.fileSystem.readText(`${location}/${directory}/${file}`);
                const recolorable = svg === null ? null : this.svgRecolorer.followingColorScheme(svg);
                if (recolorable === null)
                    continue;
                this.fileSystem.writeText(`${theme}/${directory}/${file}`, recolorable);
                written.add(relative);
                own.add(file);
                sections[directory] = this.section(index[directory]!);
                if (this.isScaledDirectory(iconTheme, directory))
                    scaledDirectories.add(directory);
            }
        }
    }

    /** A folder's entry in the index, of a kind KDE's icon loader reads (as Actions, where it knows the kind not). */
    section(entry: Record<string, string>): Record<string, string> {
        const context = entry['Context'];
        return context === undefined || KDE_CONTEXTS.includes(context) ? { ...entry } : { ...entry, Context: 'Actions' };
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
