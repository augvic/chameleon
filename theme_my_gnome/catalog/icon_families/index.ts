import type { FileSystem } from '../../environment/index.js';
import { IconFamily } from '../../models/index.js';
import type { IconThemes } from '../icon_themes/index.js';
import type { Sorting } from '../sorting/index.js';
import type { ThemeDirectories } from '../theme_directories/index.js';

const TONED_NAME = /^(.+?)[-_ ]?(dark|light)$/i;

/**
 * Groups the light and dark variants icon packs install side by side (Papirus, Papirus-Dark, Papirus-Light;
 * breeze, breeze-dark) into one family, so the user picks a theme once and the variant that suits each toolkit's
 * color scheme is used. An explicit light or dark variant wins, and the plain theme covers the tone that has none.
 */
export class IconFamilies {
    private stamp = '';
    private cached: IconFamily[] = [];

    constructor(
        private readonly iconThemes: IconThemes,
        private readonly themeDirectories: ThemeDirectories,
        private readonly fileSystem: FileSystem,
        private readonly sorting: Sorting,
    ) {}

    /** Cached until a theme folder appears or disappears: the quick switcher asks for this on every switch. */
    available(): IconFamily[] {
        const stamp = this.directoriesStamp();
        if (stamp !== this.stamp) {
            this.stamp = stamp;
            this.cached = this.group(this.iconThemes.available().map(entry => entry.name));
        }
        return this.cached;
    }

    /** The family of a family name or of any of its variants, so profiles that name a variant still work. */
    find(name: string): IconFamily | null {
        const folded = name.toLowerCase();
        return this.available().find(family => family.name.toLowerCase() === folded || family.members.some(member => member.toLowerCase() === folded)) ?? null;
    }

    familyName(name: string): string {
        return this.find(name)?.name ?? name;
    }

    variant(name: string, dark: boolean): string {
        return this.find(name)?.variant(dark) ?? name;
    }

    group(names: readonly string[]): IconFamily[] {
        const groups = new Map<string, Map<string, string>>();
        const bases = new Map<string, string>();
        for (const name of names) {
            const match = TONED_NAME.exec(name);
            const [base, tone] = match ? [match[1]!, match[2]!.toLowerCase()] : [name, 'plain'];
            const key = base.toLowerCase();
            if (!groups.has(key))
                groups.set(key, new Map());
            groups.get(key)!.set(tone, name);
            if (!bases.has(key))
                bases.set(key, base);
        }
        const families = [...groups.entries()].map(([key, members]) => this.family(bases.get(key)!, members));
        return this.sorting.byLowercase(families, family => family.name);
    }

    family(base: string, members: ReadonlyMap<string, string>): IconFamily {
        if (members.size === 1) {
            const only = [...members.values()][0]!;
            return new IconFamily(only, only, only, [only]);
        }
        const plain = members.get('plain');
        const light = members.get('light') ?? plain ?? members.get('dark')!;
        const dark = members.get('dark') ?? plain ?? members.get('light')!;
        return new IconFamily(plain ?? base, light, dark, this.sorting.byLowercase([...members.values()], name => name));
    }

    directoriesStamp(): string {
        return this.themeDirectories.iconRoots().map(root => `${root}:${this.fileSystem.modified(root) ?? ''}`).join('|');
    }
}
