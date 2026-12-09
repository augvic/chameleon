import type Gio from 'gi://Gio';

import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { Logger } from '../../logger/index.js';
import type { BlurLook, ShellBlurStyle } from '../../palette/index.js';
import type { Preferences } from '../../preferences/index.js';
import { StShellStyles } from '../shell_styles/index.js';
import { SurfaceBlur } from './surface_blur/index.js';
import { WindowBlur } from './window_blur/index.js';

/**
 * Theme My GNOME's own blur, in place of Blur my Shell: it follows the look last applied, kept in the extension's
 * settings, so it comes back when GNOME Shell starts and changes the moment a new look is applied.
 */
export class ShellBlur {
    private readonly surfaces = new SurfaceBlur();
    private readonly windows = new WindowBlur();
    private readonly styles = new StShellStyles();
    private changed = 0;

    constructor(
        private readonly settings: Gio.Settings,
        private readonly preferences: Preferences,
        private readonly style: ShellBlurStyle,
        private readonly configuration: Configuration,
        private readonly fileSystem: FileSystem,
        private readonly logger: Logger,
    ) {}

    enable(): void {
        this.changed = this.settings.connect('changed::shell-blur', () => this.update());
        this.update();
    }

    disable(): void {
        if (this.changed)
            this.settings.disconnect(this.changed);
        this.changed = 0;
        this.clear();
    }

    private update(): void {
        const look = this.read();
        if (look === null) {
            this.clear();
            return;
        }
        const radius = this.style.radius(look);
        const stylesheet = this.style.stylesheet(look);
        const path = this.configuration.join(this.configuration.cacheHome, 'theme-my-gnome', `blur-${this.digest(stylesheet)}.css`);
        if (this.fileSystem.readText(path) !== stylesheet)
            this.fileSystem.writeText(path, stylesheet);
        this.styles.load(path);
        this.surfaces.enable(radius);
        if (look.windows)
            this.windows.enable(radius);
        else
            this.windows.disable();
    }

    private clear(): void {
        this.windows.disable();
        this.surfaces.disable();
        this.styles.clear();
    }

    private read(): BlurLook | null {
        const text = this.preferences.shellBlur();
        if (!text)
            return null;
        try {
            return JSON.parse(text) as BlurLook;
        } catch (error) {
            this.logger.error('The blur setting cannot be read', error);
            return null;
        }
    }

    /** Named after its contents: the Shell keeps a stylesheet it loaded once, so a changed one needs a new name. */
    private digest(text: string): string {
        let hash = 0;
        for (let index = 0; index < text.length; index++)
            hash = (hash * 31 + text.charCodeAt(index)) >>> 0;
        return hash.toString(16).padStart(8, '0');
    }
}
