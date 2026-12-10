import type { KdeColorSchemes } from '../../../catalog/index.js';
import type { FileSystem, IniEditor } from '../../../environment/index.js';
import type { ColorMath, Sections } from '../../../palette/index.js';

const COLOR_GROUPS = ['Colors:Window', 'Colors:View', 'Colors:Button', 'Colors:Selection', 'Colors:Tooltip', 'Colors:Complementary', 'Colors:Header'];
/** Names the scheme a generated one was built from, so the look applied can be read back. */
export const BASE_KEY = 'X-Theme-My-Gnome-Base';
/** The same, as Chameleon wrote it. */
export const LEGACY_BASE_KEY = 'X-Chameleon-Base';

/**
 * Builds a complete KDE color scheme from a base one, with the accent color on top. KDE Frameworks 6 reads colors
 * from the scheme file named in kdeglobals, not from kdeglobals itself, and many schemes (all of Kvantum's) leave
 * out groups such as Header, which then fall back to light defaults.
 */
export class ColorSchemeComposer {
    constructor(
        private readonly kdeColorSchemes: KdeColorSchemes,
        private readonly iniEditor: IniEditor,
        private readonly colorMath: ColorMath,
        private readonly fileSystem: FileSystem,
    ) {}

    /**
     * fallback is the base's colors, for a base that has no file: a scheme of the user's whose file is gone, or one
     * taken over from Kvantum, which only ever had its own.
     */
    compose(base: string, accent: string, fallback: Sections | null = null): Sections {
        const path = this.kdeColorSchemes.find(base);
        const sections = path !== null ? this.schemeSections(path) : JSON.parse(JSON.stringify(fallback ?? {})) as Sections;
        this.fillMissingGroups(sections);
        this.applyAccent(sections, accent);
        const general = (sections['General'] ??= {});
        // The base's translated names would list the generated scheme as a second "Breeze Light" in KDE apps' menus.
        for (const key of Object.keys(general))
            if (key.startsWith('Name['))
                delete general[key];
        general[BASE_KEY] = base;
        return sections;
    }

    schemeSections(path: string): Sections {
        const read = this.iniEditor.parse(this.fileSystem.readText(path) ?? '');
        return Object.fromEntries(Object.entries(read).filter(([section]) => section).map(([section, values]) => [section, { ...values }]));
    }

    fillMissingGroups(sections: Sections): void {
        const window = sections['Colors:Window'] ?? {};
        for (const group of COLOR_GROUPS)
            sections[group] = { ...window, ...(sections[group] ?? {}) };
        sections['Colors:Header][Inactive'] = { ...sections['Colors:Header'], ...(sections['Colors:Header][Inactive'] ?? {}) };
    }

    applyAccent(sections: Sections, accent: string): void {
        const math = this.colorMath;
        const accentRgb = math.toKde(accent);
        for (const group of [...COLOR_GROUPS, 'Colors:Header][Inactive'])
            Object.assign(sections[group]!, { DecorationFocus: accentRgb, DecorationHover: accentRgb });
        Object.assign(sections['Colors:Selection']!, {
            BackgroundNormal: accentRgb,
            BackgroundAlternate: math.toKde(math.mix(accent, '#000000', 0.25)),
            ForegroundNormal: math.toKde(math.readableForeground(accent)),
            ForegroundActive: math.toKde(math.readableForeground(accent)),
        });
        const general = (sections['General'] ??= {});
        general['AccentColor'] = accentRgb;
        general['LastUsedCustomAccentColor'] = accentRgb;
    }

    render(sections: Sections): string {
        return Object.entries(sections)
            .map(([section, values]) => `[${section}]\n${Object.entries(values).map(([key, value]) => `${key}=${value}\n`).join('')}`)
            .join('\n');
    }
}
