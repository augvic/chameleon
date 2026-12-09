import type { KvantumThemes } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { Appearance, CustomScheme, ToolkitChoices } from '../../models/index.js';
import type { ColorMath, CustomSchemeBuilder } from '../../palette/index.js';
import { QT_SCHEME_THEME_PREFIX } from '../../synchronization/index.js';
import type { Backend } from '../backend/index.js';
import { ThemePainter } from './theme_painter/index.js';
import type { Trio } from './theme_painter/index.js';

/** Names of the translucent themes generated before, this extension's and Chameleon's, removed once replaced. */
const GENERATED_PREFIXES = [QT_SCHEME_THEME_PREFIX, 'Chameleon-Qt-'];
// Kvantum's GNOME-like themes, light and dark: the shapes the translucent Qt theme is drawn with.
const BASES = { light: 'KvGnome', dark: 'KvGnomeDark' };
// Apps that draw video or 3D in their windows: kept opaque, as Kvantum's own translucent themes do.
const OPAQUE_APPS = 'kaffeine,kmplayer,subtitlecomposer,kdenlive,vlc,smplayer,smplayer2,avidemux,avidemux2_qt4,avidemux3_qt4,avidemux3_qt5,'
    + 'kamoso,QtCreator,VirtualBox,VirtualBoxVM,trojita,dragon,digikam,lyx,mpv,haruna,krita,obs';
// How much of their own opacity widget backgrounds keep over the window's translucent background (fields, buttons,
// bars, lists and filled panels): enough to stand apart from it, little enough that the desktop still shows through.
const LAYER = 0.4;
const WINDOW_TRANSLUCENT: Readonly<Record<string, string>> = { interior: 'true', 'interior.element': 'window', 'frame.expansion': '0' };

/**
 * Writes the Kvantum theme that makes Qt windows translucent in a custom color scheme. Only Kvantum's style can draw
 * Qt windows with see-through backgrounds while their text stays solid, so a translucent scheme dresses Qt in a
 * theme of its own: Kvantum's GNOME-like theme, light or dark, painted in the scheme's colors and accent, with its
 * window backgrounds at the scheme's opacity and blur asked of the compositor. Opaque schemes need none.
 */
export class KvantumSchemeTheme implements Backend {
    readonly key = 'kvantum_scheme_theme';
    readonly label = 'Kvantum translucent theme';
    readonly description = "~/.config/Kvantum/ThemeMyGnome-Qt-*: a Kvantum theme in the color scheme's colors, for translucent Qt windows.";
    private readonly themes: string;
    private readonly painter: ThemePainter;

    constructor(
        configuration: Configuration,
        private readonly kvantumThemes: KvantumThemes,
        private readonly customSchemeBuilder: CustomSchemeBuilder,
        private readonly colorMath: ColorMath,
        private readonly fileSystem: FileSystem,
    ) {
        this.themes = configuration.join(configuration.configHome, 'Kvantum');
        this.painter = new ThemePainter(colorMath);
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        const name = toolkits.kvantumTheme;
        if (!name.startsWith(QT_SCHEME_THEME_PREFIX) || toolkits.palette === null)
            return;
        const base = this.kvantumThemes.find(BASES[toolkits.qtDark ? 'dark' : 'light']);
        if (base === null)
            return;
        for (const [fileName, text] of Object.entries(this.render(base, name, toolkits.palette, appearance.colors.accent))) {
            const path = `${this.themes}/${name}/${fileName}`;
            if (this.fileSystem.readText(path) !== text)
                this.fileSystem.writeText(path, text);
        }
        this.removeOldThemes(name);
    }

    render(base: string, name: string, scheme: CustomScheme, accent: string): Record<string, string> {
        const baseName = base.slice(base.lastIndexOf('/') + 1);
        const kvconfig = this.fileSystem.readText(`${base}/${baseName}.kvconfig`) ?? '';
        const colors = this.sections(kvconfig)['GeneralColors'] ?? {};
        const baseColors: Trio = [
            this.resolve(colors['window.color'] ?? '#ffffff'), this.resolve(colors['window.text.color'] ?? '#000000'), this.resolve(colors['highlight.color'] ?? '#3584e4'),
        ];
        const schemeColors: Trio = [scheme.background, scheme.text, this.colorMath.normalize(accent)];
        const files: Record<string, string> = { [`${name}.kvconfig`]: this.kvconfig(kvconfig, baseColors, schemeColors, scheme, accent) };
        const svg = this.fileSystem.readText(`${base}/${baseName}.svg`);
        if (svg !== null)
            files[`${name}.svg`] = this.withWindow(this.painter.paintSvg(svg, baseColors, schemeColors, LAYER), scheme);
        return files;
    }

    /**
     * The window's background, at the scheme's opacity: Kvantum draws translucent windows with this element (named
     * in [WindowTranslucent]) rather than the palette, so the palette's window color can stay a light layer for the
     * panels that fill themselves with it.
     */
    withWindow(svg: string, scheme: CustomScheme): string {
        const window = `<rect id="window-normal" x="-1000" y="-1000" width="32" height="32" style="fill:${scheme.background};fill-opacity:${scheme.alpha.toFixed(2)}"/>`;
        const closing = svg.lastIndexOf('</svg>');
        return closing >= 0 ? `${svg.slice(0, closing)}${window}\n${svg.slice(closing)}` : svg;
    }

    kvconfig(source: string, base: Trio, painted: Trio, scheme: CustomScheme, accent: string): string {
        const overrides: Record<string, Readonly<Record<string, string>>> = {
            '%General': this.general(scheme), GeneralColors: this.generalColors(scheme, accent), Hacks: this.hacks(scheme), WindowTranslucent: WINDOW_TRANSLUCENT,
        };
        let text = source;
        if (!text.includes('[WindowTranslucent]'))
            text = `${text.replace(/\n+$/, '')}\n\n[WindowTranslucent]\n`;
        if (!text.includes('[Hacks]'))
            text = `${text.replace(/\n+$/, '')}\n\n[Hacks]\n`;
        const lines: string[] = [];
        let pending = new Map<string, string>();
        /** Keys the base theme lacks go at the end of their section, before the blank lines that close it. */
        const closeSection = (): void => {
            let blanks = 0;
            while (lines.length > 0 && !lines[lines.length - 1]!.trim()) {
                lines.pop();
                blanks++;
            }
            lines.push(...[...pending].map(([key, value]) => `${key}=${value}`), ...Array<string>(blanks).fill(''));
        };
        for (const line of this.splitLines(text)) {
            const stripped = line.trim();
            if (stripped.startsWith('[') && stripped.endsWith(']')) {
                closeSection();
                pending = new Map(Object.entries(overrides[stripped.slice(1, -1)] ?? {}));
                lines.push(line);
                continue;
            }
            const separator = line.indexOf('=');
            const key = (separator < 0 ? line : line.slice(0, separator)).trim();
            if (separator >= 0 && pending.has(key)) {
                lines.push(`${key}=${pending.get(key)}`);
                pending.delete(key);
            } else if (separator >= 0 && key.includes('color')) {
                lines.push(`${key}=${this.painter.paint(line.slice(separator + 1).trim(), base, painted)}`);
            } else {
                lines.push(line);
            }
        }
        closeSection();
        return `${lines.join('\n')}\n`;
    }

    general(scheme: CustomScheme): Record<string, string> {
        const blurred = scheme.blur > 0 ? 'true' : 'false';
        return {
            comment: `${scheme.name}, translucent, by Theme My GNOME`,
            composite: 'true',
            translucent_windows: 'true',
            // The window's own element carries the opacity (see withWindow); lowering it again would double it.
            reduce_window_opacity: '0',
            blurring: blurred,
            popup_blurring: blurred,
            opaque: OPAQUE_APPS,
        };
    }

    /** Views some apps paint themselves, made see-through as Kvantum's own translucent themes do. */
    hacks(scheme: CustomScheme): Record<string, string> {
        return {
            blur_translucent: scheme.blur > 0 ? 'true' : 'false',
            transparent_dolphin_view: 'true',
            transparent_ktitle_label: 'true',
            transparent_pcmanfm_sidepane: 'true',
            transparent_pcmanfm_view: 'true',
        };
    }

    generalColors(scheme: CustomScheme, accentColor: string): Record<string, string> {
        const builder = this.customSchemeBuilder;
        const math = this.colorMath;
        const accent = math.normalize(accentColor);
        const muted = builder.mutedText(scheme);
        // Panels, lists and views fill themselves with these, over the window's background: a light layer of them.
        const layer = Math.round(LAYER * 255).toString(16).padStart(2, '0');
        const alternate = math.mix(scheme.surface, scheme.text, 0.04);
        return {
            'window.color': scheme.background + layer,
            'inactive.window.color': scheme.background + layer,
            'base.color': scheme.surface + layer,
            'inactive.base.color': scheme.surface + layer,
            'alt.base.color': alternate + layer,
            'inactive.alt.base.color': alternate + layer,
            'button.color': builder.button(scheme),
            'highlight.color': accent,
            'inactive.highlight.color': accent,
            'text.color': scheme.text,
            'inactive.text.color': scheme.text,
            'window.text.color': scheme.text,
            'inactive.window.text.color': muted,
            'button.text.color': scheme.text,
            'disabled.text.color': muted,
            'highlight.text.color': math.readableForeground(accent),
            'progress.indicator.text.color': math.readableForeground(accent),
        };
    }

    sections(text: string): Record<string, Record<string, string>> {
        const sections: Record<string, Record<string, string>> = {};
        let current: Record<string, string> = {};
        for (const line of this.splitLines(text)) {
            const stripped = line.trim();
            if (stripped.startsWith('[') && stripped.endsWith(']')) {
                current = sections[stripped.slice(1, -1)] ??= {};
            } else if (stripped.includes('=')) {
                const separator = stripped.indexOf('=');
                current[stripped.slice(0, separator).trim()] = stripped.slice(separator + 1).trim();
            }
        }
        return sections;
    }

    resolve(value: string): string {
        const named = ({ white: '#ffffff', black: '#000000' } as Record<string, string>)[value.toLowerCase()] ?? value;
        return this.colorMath.isValid(named.slice(0, 7)) ? this.colorMath.normalize(named.slice(0, 7)) : '#808080';
    }

    removeOldThemes(keep: string): void {
        for (const name of this.fileSystem.list(this.themes))
            if (name !== keep && GENERATED_PREFIXES.some(prefix => name.startsWith(prefix)))
                this.fileSystem.removeTree(`${this.themes}/${name}`);
    }

    splitLines(text: string): string[] {
        const lines = text.split(/\r\n|\r|\n/);
        if (lines[lines.length - 1] === '')
            lines.pop();
        return lines;
    }
}
