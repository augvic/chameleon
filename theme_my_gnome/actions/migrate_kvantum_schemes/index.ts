import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniEditor } from '../../environment/index.js';
import { CustomScheme } from '../../models/index.js';
import type { ColorMath } from '../../palette/index.js';
import type { CustomSchemeCodec } from '../../serialization/index.js';
import { format, ngettext } from '../../translation/index.js';

/** Where Theme My GNOME notes that Kvantum's schemes were taken over. */
export interface KvantumMigrationPreferences {
    migratedKvantumSchemes(): boolean;
    setMigratedKvantumSchemes(): void;
}

/** Themes Theme My GNOME and Chameleon wrote for translucent schemes: their own schemes already, not Kvantum's. */
const GENERATED = ['ThemeMyGnome-Qt-', 'Chameleon-Qt-'];
/** The two color names Kvantum's own themes use. */
const NAMED: Readonly<Record<string, string>> = { white: '#ffffff', black: '#000000' };

/**
 * Turns every installed Kvantum theme's colors into a Theme My GNOME color scheme, and points the profiles that use
 * one at it: Qt apps are dressed by Theme My GNOME's own library now, so Kvantum can be removed and its colors kept.
 * Only the colors come along; Kvantum's shapes and effects stay behind, as every app is drawn flat. Runs once.
 */
export class MigrateKvantumSchemes {
    constructor(
        private readonly configuration: Configuration,
        private readonly preferences: KvantumMigrationPreferences,
        private readonly iniEditor: IniEditor,
        private readonly codec: CustomSchemeCodec,
        private readonly colorMath: ColorMath,
        private readonly fileSystem: FileSystem,
    ) {}

    /** What was taken over, in words; empty when there was nothing or it ran before. */
    execute(): string[] {
        if (this.preferences.migratedKvantumSchemes())
            return [];
        const schemes = new Map<string, string>();
        for (const [name, path] of this.themes()) {
            const scheme = this.scheme(name, path);
            if (scheme === null)
                continue;
            const target = `${this.configuration.schemesDirectory}/${scheme.slug}.json`;
            // A scheme of the same name the user already has is theirs: it stays, and the profiles use it.
            if (!this.fileSystem.exists(target))
                this.fileSystem.writeText(target, this.codec.dumps(scheme));
            schemes.set(name, scheme.identifier);
        }
        const profiles = this.repointProfiles(schemes);
        this.removeGeneratedThemes();
        this.preferences.setMigratedKvantumSchemes();
        const done: string[] = [];
        if (schemes.size > 0)
            done.push(format(ngettext('%s Kvantum color scheme', '%s Kvantum color schemes', schemes.size), schemes.size));
        if (profiles > 0)
            done.push(format(ngettext('%s profile pointed at it', '%s profiles pointed at them', profiles), profiles));
        return done;
    }

    /** Each installed theme's name and settings file; the user's own copy wins over the system's. */
    themes(): Map<string, string> {
        const c = this.configuration;
        const themes = new Map<string, string>();
        for (const root of [c.join(c.configHome, 'Kvantum'), ...c.dataDirs.map(directory => c.join(directory, 'Kvantum'))]) {
            for (const name of this.fileSystem.list(root).sort()) {
                const path = `${root}/${name}/${name}.kvconfig`;
                if (!themes.has(name) && !GENERATED.some(prefix => name.startsWith(prefix)) && this.fileSystem.isFile(path))
                    themes.set(name, path);
            }
        }
        return themes;
    }

    /** The theme's window, list and text colors; Kvantum has no title bar color, so the header is the window's. */
    scheme(name: string, path: string): CustomScheme | null {
        const colors = this.iniEditor.read(path)['GeneralColors'] ?? {};
        const color = (...keys: string[]): string | null => {
            for (const key of keys) {
                const value = this.color(colors[key] ?? '');
                if (value !== null)
                    return value;
            }
            return null;
        };
        const window = color('window.color');
        const text = color('window.text.color', 'text.color');
        if (window === null || text === null)
            return null;
        const slug = `kvantum-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'theme'}`;
        return new CustomScheme(name, slug, window, color('base.color') ?? window, window, text);
    }

    /** #rgb, #rrggbb, #rrggbbaa (its alpha dropped) or one of Kvantum's color names. */
    color(raw: string): string | null {
        const value = raw.trim().toLowerCase();
        if (NAMED[value])
            return NAMED[value];
        const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})([0-9a-f]{2})?$/.exec(value);
        return hex && this.colorMath.isValid(`#${hex[1]}`) ? this.colorMath.normalize(`#${hex[1]}`) : null;
    }

    /** The Kvantum themes Theme My GNOME and Chameleon wrote for translucent schemes, of no use now. */
    removeGeneratedThemes(): void {
        const root = this.configuration.join(this.configuration.configHome, 'Kvantum');
        for (const name of this.fileSystem.list(root))
            if (GENERATED.some(prefix => name.startsWith(prefix)))
                this.fileSystem.removeTree(`${root}/${name}`);
    }

    /** Profiles name a Kvantum theme by its KDE scheme's name, which goes when Kvantum does: the new scheme instead. */
    repointProfiles(schemes: ReadonlyMap<string, string>): number {
        let changed = 0;
        const directory = this.configuration.profilesDirectory;
        for (const file of this.fileSystem.list(directory).filter(name => name.endsWith('.json'))) {
            const path = `${directory}/${file}`;
            let document: { appearance?: { themes?: { color_scheme?: unknown } } };
            try {
                document = JSON.parse(this.fileSystem.readText(path) ?? '');
            } catch {
                continue;
            }
            const themes = document.appearance?.themes;
            const scheme = typeof themes?.color_scheme === 'string' ? schemes.get(themes.color_scheme) : undefined;
            if (themes === undefined || scheme === undefined)
                continue;
            themes.color_scheme = scheme;
            this.fileSystem.writeText(path, `${JSON.stringify(document, null, 2)}\n`);
            changed++;
        }
        return changed;
    }
}
