import { ColorSchemeEntry, CustomScheme } from '../../models/index.js';
import type { ColorMath, CustomSchemeBuilder } from '../../palette/index.js';
import type { CustomSchemes } from '../custom_schemes/index.js';
import type { KdeColorSchemes } from '../kde_color_schemes/index.js';

const ADWAITA_PREFIX = 'adwaita:';
/** GNOME's own colors; Qt apps get the Breeze scheme closest to them. */
export const ADWAITA: Readonly<Record<'light' | 'dark', Readonly<Record<string, string>>>> = {
    light: { window: '#fafafb', text: '#222226', base: '#ffffff', button: '#e8e8ea', header: '#ebebed', border: '#d0d0d4' },
    dark: { window: '#222226', text: '#ffffff', base: '#1d1d20', button: '#3a3a3e', header: '#2e2e32', border: '#46464b' },
};
const ADWAITA_QT = { light: 'BreezeLight', dark: 'BreezeDark' };

/**
 * Every color scheme the user can pick, in one list for the whole desktop: GNOME's Adwaita, every installed KDE
 * scheme and the user's own (Kvantum's, taken over, among them). Each one is read down to the four colors GTK apps are dressed
 * in, so any of them works for GTK and Qt alike.
 */
export class ColorSchemes {
    constructor(
        private readonly kdeColorSchemes: KdeColorSchemes,
        private readonly customSchemes: CustomSchemes,
        private readonly colorMath: ColorMath,
        private readonly customSchemeBuilder: CustomSchemeBuilder,
    ) {}

    available(): ColorSchemeEntry[] {
        const custom = this.customSchemes.available();
        // A KDE scheme the user's own has taken over (Kvantum's, migrated) is listed once, as theirs.
        const customFiles = new Set([...custom.map(scheme => scheme.kdeName), ...custom.map(scheme => scheme.name)]);
        const installed = this.kdeColorSchemes.available().filter(name => !customFiles.has(name)).map(name => this.kdeEntry(name));
        // GNOME's own, too, once the user has edited it: the edited copy takes its place.
        const adwaita = [this.adwaita(false), this.adwaita(true)].filter(entry => !customFiles.has(entry.name));
        return [...adwaita, ...custom.map(scheme => this.customEntry(scheme)), ...installed];
    }

    /**
     * The scheme a profile names. A scheme that is no longer installed falls back on Adwaita, light or dark as its
     * name suggests, so an old or shared profile still applies.
     */
    find(identifier: string): ColorSchemeEntry {
        if (identifier.startsWith(ADWAITA_PREFIX)) {
            const entry = this.adwaita(identifier === `${ADWAITA_PREFIX}dark`);
            return this.editedCopy(entry.name) ?? entry;
        }
        if (this.customSchemes.isCustom(identifier)) {
            const scheme = this.customSchemes.find(identifier);
            if (scheme !== null)
                return this.customEntry(scheme);
        } else {
            const custom = this.customSchemes.findByKdeName(identifier);
            if (custom !== null)
                return this.customEntry(custom);
            if (this.kdeColorSchemes.find(identifier) !== null)
                return this.editedCopy(identifier) ?? this.kdeEntry(identifier);
        }
        return this.adwaita(identifier.toLowerCase().includes('dark'));
    }

    /** The user's own copy of a scheme by that name, which takes the place of the one it was made from. */
    private editedCopy(name: string): ColorSchemeEntry | null {
        const copy = this.customSchemes.available().find(scheme => scheme.name === name);
        return copy === undefined ? null : this.customEntry(copy);
    }

    adwaita(dark: boolean): ColorSchemeEntry {
        const tone = dark ? 'dark' : 'light';
        const palette = ADWAITA[tone];
        const name = `Adwaita ${dark ? 'Dark' : 'Light'}`;
        const colors = new CustomScheme(name, `adwaita-${tone}`, palette['window']!, palette['base']!, palette['header']!, palette['text']!);
        return new ColorSchemeEntry(`${ADWAITA_PREFIX}${tone}`, name, 'adwaita', colors, ADWAITA_QT[tone], dark);
    }

    customEntry(scheme: CustomScheme): ColorSchemeEntry {
        return new ColorSchemeEntry(scheme.identifier, scheme.name, 'custom', scheme, scheme.kdeName, this.customSchemeBuilder.isDark(scheme));
    }

    kdeEntry(name: string): ColorSchemeEntry {
        const colors = this.kdeColors(name);
        return new ColorSchemeEntry(name, name, 'kde', colors, name, this.customSchemeBuilder.isDark(colors));
    }

    kdeColors(name: string): CustomScheme {
        const groups = this.kdeColorSchemes.read(name);
        const fallback = ADWAITA[name.toLowerCase().includes('dark') ? 'dark' : 'light'];
        const color = (group: string, key: string, otherwise: string): string => {
            const raw = groups[group]?.[key] || groups['Colors:Window']?.[key] || '';
            const channels = raw.split(',').slice(0, 3).map(channel => channel.trim());
            if (channels.length === 3 && channels.every(channel => /^\d+$/.test(channel)))
                return this.colorMath.fromRgb(channels.map(channel => Number.parseInt(channel, 10)) as unknown as [number, number, number]);
            return otherwise;
        };
        const window = color('Colors:Window', 'BackgroundNormal', fallback['window']!);
        return new CustomScheme(
            name,
            `kde-${this.customSchemes.slugFor(name)}`,
            window,
            color('Colors:View', 'BackgroundNormal', fallback['base']!),
            color('Colors:Header', 'BackgroundNormal', window),
            color('Colors:Window', 'ForegroundNormal', fallback['text']!),
        );
    }
}
