import GLib from 'gi://GLib';

import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { CustomScheme } from '../../models/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { ColorMath } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';

/** GNOME's own overview colors, for schemes whose colors cannot be read. */
const FALLBACK = {
    light: new CustomScheme('Adwaita Light', 'adwaita-light', '#ebebed', '#fafafb', '#ebebed', '#222226'),
    dark: new CustomScheme('Adwaita Dark', 'adwaita-dark', '#222226', '#38383b', '#2e2e32', '#fafafb'),
};
const STYLESHEET_PREFIX = 'overview-';

/** Puts a stylesheet on GNOME Shell's theme, over GNOME's own, replacing the one put there before. */
export interface ShellStyles {
    load(path: string): void;
    clear(): void;
    /** The stylesheet GNOME Shell shows now, or ''. */
    current(): string;
}

/**
 * Dresses GNOME Shell in the color scheme. GNOME's light style only lightens the top bar and menus, and both styles
 * keep the overview, app grid, folders, search and dash in GNOME's own dark gray: a stylesheet with those parts in
 * the scheme's colors goes on top of GNOME's own theme, whichever style it is in, with the top bar and the dock, which
 * GNOME draws only black or white. The extension puts it there
 * itself, so neither a shell theme nor the User Themes extension is needed.
 */
export class GnomeShellTheme implements Backend {
    readonly key = 'gnome_shell_theme';
    readonly label = 'GNOME Shell';
    readonly description = "The overview, top bar, dock, menus, dialogs, notifications and popups in the color scheme's colors.";
    private readonly directory: string;

    constructor(
        configuration: Configuration,
        private readonly templatePath: string,
        private readonly shellTemplatePath: string,
        private readonly colorMath: ColorMath,
        private readonly fileSystem: FileSystem,
        private readonly shellStyles: ShellStyles,
    ) {
        this.directory = configuration.join(configuration.applicationData, 'shell');
    }

    isAvailable(): boolean {
        return this.fileSystem.isFile(this.templatePath);
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {
        this.shellStyles.clear();
    }

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        const palette = toolkits.palette;
        const accent = appearance.colors.accent;
        const scheme = palette ?? FALLBACK[toolkits.gtkDark ? 'dark' : 'light'];
        let stylesheet = this.stylesheet(scheme, toolkits.gtkDark, accent);
        // A scheme with blur has the top bar and dock tinted by the blur's own stylesheet.
        if (palette !== null && palette.blur <= 0)
            stylesheet += this.barsStylesheet(palette);
        stylesheet += this.nativeDockStylesheet(scheme, appearance.applications.dockRadius);
        if (palette !== null)
            stylesheet += this.dockIconsStylesheet(palette);
        stylesheet += this.widgetsStylesheet(scheme, toolkits.gtkDark, accent);
        // Named after its contents: the Shell keeps a stylesheet it loaded once, so a changed one needs a new name.
        const name = `${STYLESHEET_PREFIX}${(GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, stylesheet, -1) ?? '').slice(0, 10)}.css`;
        const path = `${this.directory}/${name}`;
        if (this.fileSystem.readText(path) !== stylesheet)
            this.fileSystem.writeText(path, stylesheet);
        // The one the Shell shows now stays until the Shell has let it go: it reads its stylesheets again whenever
        // GNOME's own style changes, and a missing one keeps it from taking the new style at all.
        const shown = this.shellStyles.current();
        this.shellStyles.load(path);
        for (const old of this.fileSystem.list(this.directory))
            if (old !== name && `${this.directory}/${old}` !== shown && old.startsWith(STYLESHEET_PREFIX))
                this.fileSystem.removeTree(`${this.directory}/${old}`);
    }

    stylesheet(scheme: CustomScheme, dark: boolean, accentColor?: string): string {
        const math = this.colorMath;
        const background = scheme.background;
        const text = scheme.text;
        // The dash and search results sit on the overview: they need to stand apart from it even when a scheme's
        // surface is its background.
        const surface = this.surface(scheme);
        const values: Record<string, string> = {
            '@OVERVIEW@': background,
            '@SURFACE@': surface,
            '@ENTRY@': math.mix(surface, text, 0.08),
            '@ENTRY_HOVER@': math.mix(surface, text, 0.14),
            '@ENTRY_DISABLED@': math.mix(background, text, 0.04),
            '@THUMBNAIL@': math.mix(background, text, 0.15),
            '@DIM@': math.mix(text, background, 0.35),
            '@INK@': text,
            '@INK_RGB@': this.rgb(text),
            '@SURFACE_RGB@': this.rgb(surface),
            '@OVERVIEW_RGB@': this.rgb(background),
            '@SHADE@': dark ? 'st-lighten' : 'st-darken',
        };
        let body = this.fileSystem.readText(this.templatePath) ?? '';
        for (const [placeholder, value] of Object.entries(values))
            body = body.replaceAll(placeholder, value);
        return this.accentColors(body, accentColor);
    }

    /**
     * The top bar and Dash to Dock's dock in the scheme's background and text: GNOME draws them black or white,
     * following only its light or dark style. Each selector gets a rule of its own: GNOME Shell weighs a rule with
     * several selectors below what its selectors would weigh alone. The overview keeps its transparent top bar, and
     * the dock there stands apart from the overview in the scheme's surface, as the overview's dash does.
     */
    barsStylesheet(scheme: CustomScheme): string {
        const background = scheme.background;
        const ink = scheme.text;
        const inkRgb = this.rgb(ink);
        const hover = `box-shadow: inset 0 0 0 100px rgba(${inkRgb}, 0.17);`;
        const active = `box-shadow: inset 0 0 0 100px rgba(${inkRgb}, 0.28);`;
        const activeHover = `box-shadow: inset 0 0 0 100px rgba(${inkRgb}, 0.32);`;
        const rules: [string, string][] = [
            ['#panel', `background-color: ${background};\n  box-shadow: inset 0 -0.5px 0 0 rgba(${inkRgb}, 0.1);`],
            ['#panel .panel-button', `color: ${ink};`],
            ['#panel .panel-button:focus', hover],
            ['#panel .panel-button:hover', hover],
            ['#panel .panel-button:active', active],
            ['#panel .panel-button:checked', active],
            ['#panel .panel-button:active:hover', activeHover],
            ['#panel .panel-button:checked:hover', activeHover],
            ['#panel .panel-button#panelActivities .workspace-dot', `background-color: ${ink};`],
            ['#panel .panel-button.clock-display', `color: ${ink};`],
            ['#panel .panel-button.clock-display:focus .clock', hover],
            ['#panel .panel-button.clock-display:hover .clock', hover],
            ['#panel .panel-button.clock-display:active .clock', active],
            ['#panel .panel-button.clock-display:checked .clock', active],
            ['#panel .panel-button.clock-display:active .clock:hover', activeHover],
            ['#panel .panel-button.clock-display:checked .clock:hover', activeHover],
            ['.popup-menu-boxpointer .popup-menu-content', `background-color: ${background};`],
            ['.popup-menu-boxpointer .quick-settings', `background-color: ${background};`],
            ['#dashtodockContainer #dash .dash-background', `background-color: ${background};`],
            ['#dashtodockContainer:overview #dash .dash-background', `background-color: ${this.surface(scheme)};`],
        ];
        return [
            '',
            '/* The top bar and the dock in the color scheme. */',
            ...rules.map(([selector, declaration]) => `${selector} {\n  ${declaration} }`),
            '',
        ].join('\n\n');
    }

    /** The extension's desktop and overview dock use the active scheme's solid surface and saved corner radius. */
    nativeDockStylesheet(scheme: CustomScheme, radius: number): string {
        const surface = this.surface(scheme);
        const text = scheme.text;
        const textRgb = this.rgb(text);
        const safeRadius = Math.max(0, Math.min(40, Math.trunc(radius)));
        return [
            '/* Theme My GNOME native dock: opaque scheme surface and configurable shape. */',
            `#theme-my-gnome-native-dock {\n  background-color: ${surface};\n  border-radius: ${safeRadius}px;\n  color: ${text}; }`,
            `#theme-my-gnome-native-dock .theme-my-gnome-dock-button.focused,\n#theme-my-gnome-native-dock .theme-my-gnome-dock-button:checked {\n  background-color: rgba(${textRgb}, 0.08); }`,
            `#theme-my-gnome-native-dock .theme-my-gnome-dock-button:hover {\n  background-color: rgba(${textRgb}, 0.12); }`,
            `#theme-my-gnome-native-dock .theme-my-gnome-dock-button:focus {\n  background-color: rgba(${textRgb}, 0.16); }`,
            `#theme-my-gnome-native-dock .theme-my-gnome-dock-separator {\n  background-color: rgba(${textRgb}, 0.24); }`,
            `#theme-my-gnome-native-dock .theme-my-gnome-dock-indicator {\n  background-color: ${text}; }`,
            '',
        ].join('\n\n');
    }

    /**
     * Dash to Dock's icons on the dock's own color, scheme or blur tint: the overview's dash paints each icon in the
     * scheme's surface, which shows as darker tiles on the dock. Hover, focus and the focused app are layers of the
     * scheme's text over the dock. Two ids outweigh the overview's and Dash to Dock's rules.
     *
     * The line between the favorites and the other open apps is Dash to Dock's faint white, lost on a light dock: it
     * takes the scheme's text, stronger on a light dock. Dash to Dock's rule for it names the dock's side and how it
     * is drawn (extended, shrunk): one rule for each, the widget's type making it weigh a little more.
     */
    dockIconsStylesheet(scheme: CustomScheme): string {
        const inkRgb = this.rgb(scheme.text);
        const states: [string, string][] = [
            ['', 'transparent'],
            ['.focused', `rgba(${inkRgb}, 0.12)`],
            [':hover', `rgba(${inkRgb}, 0.1)`],
            [':focus', `rgba(${inkRgb}, 0.1)`],
            [':checked', `rgba(${inkRgb}, 0.16)`],
            [':active', `rgba(${inkRgb}, 0.2)`],
        ];
        const rules = states.flatMap(([state, color]) => ['.overview-tile', '.show-apps'].map(item =>
            `#dashtodockContainer #dash .dash-item-container ${item}${state} .overview-icon {\n  background-color: ${color}; }`));
        const line = `rgba(${inkRgb}, ${this.colorMath.luminance(scheme.background) > 0.5 ? 0.3 : 0.15})`;
        for (const side of ['bottom', 'top', 'left', 'right'])
            for (const drawn of ['', '.shrink', '.extended', '.extended.shrink'])
                rules.push(`#dashtodockContainer.${side}${drawn} #dash StWidget.dash-separator {\n  background-color: ${line}; }`);
        return ['', '/* The dock\'s icons on the dock\'s own color, and its separator in the scheme\'s text. */', ...rules, ''].join('\n\n');
    }

    /**
     * The menus, quick settings, calendar, notifications, dialogs, switchers and other popups: GNOME's own dark rules
     * for them, with GNOME's selectors so its cascade is kept whole and this stylesheet, loaded after GNOME's, wins
     * each tie. Each gray goes to its place between the scheme's background (0) and text (1); shades go towards the
     * text, whether the scheme is light or dark. The menus' own background comes with the top bar, or the blur's tint.
     */
    widgetsStylesheet(scheme: CustomScheme, dark: boolean, accentColor?: string): string {
        const math = this.colorMath;
        const accent = accentColor === undefined ? null : math.normalize(accentColor);
        const tone = (place: string) => math.mix(scheme.background, scheme.text, Number(place));
        const body = (this.fileSystem.readText(this.shellTemplatePath) ?? '')
            .replace(/@TONE_RGB([+-][\d.]+)@/g, (_match, place: string) => this.rgb(tone(place)))
            .replace(/@TONE([+-][\d.]+)@/g, (_match, place: string) => tone(place))
            .replaceAll('@SHADE@', dark ? 'st-lighten' : 'st-darken')
            .replaceAll('@DEEPEN@', dark ? 'st-darken' : 'st-lighten')
            .replaceAll('@ACCENT_INK@', accent === null
                ? dark ? 'st-mix(-st-accent-color, #ffffff, 60%)' : '-st-accent-color'
                : dark ? math.mix(accent, '#ffffff', 0.6) : accent);
        return body ? this.accentColors(`\n\n${body}`, accentColor) : '';
    }

    /** Replaces GNOME Shell's named accent colors with the exact accent saved in the appearance. */
    private accentColors(stylesheet: string, accentColor?: string): string {
        if (accentColor === undefined)
            return stylesheet;
        const accent = this.colorMath.normalize(accentColor);
        return stylesheet
            .replaceAll('-st-accent-color', accent)
            .replaceAll('-st-accent-fg-color', this.colorMath.readableForeground(accent));
    }

    /** The scheme's surface, or one that stands apart from its background when the scheme's does not. */
    private surface(scheme: CustomScheme): string {
        const math = this.colorMath;
        return Math.abs(math.luminance(scheme.surface) - math.luminance(scheme.background)) > 0.02 ? scheme.surface : math.mix(scheme.background, scheme.text, 0.08);
    }

    rgb(color: string): string {
        return this.colorMath.toRgb(color).join(', ');
    }
}
