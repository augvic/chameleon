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
 * the scheme's colors goes on top of GNOME's own theme, whichever style it is in. The extension puts it there
 * itself, so neither a shell theme nor the User Themes extension is needed.
 */
export class GnomeShellTheme implements Backend {
    readonly key = 'gnome_shell_theme';
    readonly label = 'GNOME Shell overview and dash';
    readonly description = "The overview, app grid, folders, search and dash in the color scheme's colors.";
    private readonly directory: string;

    constructor(
        configuration: Configuration,
        private readonly templatePath: string,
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

    apply(_appearance: Appearance, toolkits: ToolkitChoices): void {
        const stylesheet = this.stylesheet(toolkits.palette ?? FALLBACK[toolkits.gtkDark ? 'dark' : 'light'], toolkits.gtkDark);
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

    stylesheet(scheme: CustomScheme, dark: boolean): string {
        const math = this.colorMath;
        const background = scheme.background;
        const text = scheme.text;
        // The dash and search results sit on the overview: they need to stand apart from it even when a scheme's
        // surface is its background.
        const surface = Math.abs(math.luminance(scheme.surface) - math.luminance(background)) > 0.02 ? scheme.surface : math.mix(background, text, 0.08);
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
        return body;
    }

    rgb(color: string): string {
        return this.colorMath.toRgb(color).join(', ');
    }
}
