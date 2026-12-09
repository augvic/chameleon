import type { Configuration } from '../../../configuration/index.js';
import type { CommandRunner, FileSystem } from '../../../environment/index.js';

const SUPPORTED_EXTENSIONS = new Set(['.otf', '.ttf', '.otc', '.ttc']);

/** Finds the chosen interface font's files when it is installed only for this user, so GDM can be given a copy. */
export class SystemFont {
    private readonly userRoots: readonly string[];
    /** Copies made for GDM, by this extension and by Chameleon: never sources themselves. */
    private readonly copiedFonts: readonly string[];

    constructor(configuration: Configuration, private readonly commandRunner: CommandRunner, private readonly fileSystem: FileSystem) {
        this.userRoots = [configuration.home, configuration.join(configuration.dataHome, 'fonts')];
        this.copiedFonts = ['theme-my-gnome-login', 'chameleon-login'].map(name => configuration.join(configuration.systemRoot, 'usr/local/share/fonts', name));
    }

    filesToCopy(family: string): string[] {
        if (!this.commandRunner.exists('fc-list'))
            return [];
        const result = this.commandRunner.run(['fc-list', '-f', '%{family}\t%{file}\n']);
        if (!result.succeeded)
            return [];
        const name = family.toLowerCase();
        const matches = new Set<string>();
        for (const line of result.stdout.split('\n')) {
            const tab = line.indexOf('\t');
            if (tab < 0 || !line.slice(0, tab).split(',').some(part => part.trim().toLowerCase() === name))
                continue;
            const path = line.slice(tab + 1);
            if (path.startsWith('/') && !this.copiedFonts.some(folder => this.within(path, folder)) && this.fileSystem.isFile(path))
                matches.add(path);
        }
        if ([...matches].some(path => !this.userRoots.some(root => this.within(path, root))))
            return [];
        return [...matches].filter(path => SUPPORTED_EXTENSIONS.has(path.slice(path.lastIndexOf('.')).toLowerCase())).sort();
    }

    within(path: string, folder: string): boolean {
        return path === folder || path.startsWith(`${folder}/`);
    }
}
