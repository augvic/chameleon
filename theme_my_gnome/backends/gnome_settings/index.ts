import type { SettingsStore } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { ColorMath } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';

const INTERFACE = 'org.gnome.desktop.interface';
const WM = 'org.gnome.desktop.wm.preferences';
const SNAPSHOT_KEYS: readonly (readonly [string, string])[] = [
    [INTERFACE, 'gtk-theme'], [INTERFACE, 'icon-theme'], [INTERFACE, 'cursor-theme'], [INTERFACE, 'cursor-size'],
    [INTERFACE, 'font-name'], [INTERFACE, 'document-font-name'], [INTERFACE, 'monospace-font-name'], [INTERFACE, 'text-scaling-factor'],
    [INTERFACE, 'color-scheme'], [INTERFACE, 'accent-color'], [INTERFACE, 'font-antialiasing'], [INTERFACE, 'font-hinting'],
    [INTERFACE, 'font-rgba-order'], [WM, 'titlebar-font'],
];

/** GNOME's own interface settings, read by GNOME Shell, libadwaita apps and the settings portal. */
export class GnomeSettings implements Backend {
    readonly key = 'gnome_settings';
    readonly label = 'GNOME settings';
    readonly description = 'org.gnome.desktop.interface keys, read by GNOME, libadwaita apps and the GTK settings portal.';

    constructor(private readonly gsettings: SettingsStore, private readonly fontFormatter: FontFormatter, private readonly colorMath: ColorMath) {}

    isAvailable(): boolean {
        return this.gsettings.hasKey(INTERFACE, 'gtk-theme');
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        const snapshot: Record<string, string> = {};
        for (const [schema, key] of SNAPSHOT_KEYS) {
            const value = this.gsettings.get(schema, key);
            if (value !== null)
                snapshot[`${schema}/${key}`] = value;
        }
        return snapshot;
    }

    restoreSettings(values: Readonly<Record<string, string>>): void {
        for (const [compound, value] of Object.entries(values)) {
            const slash = compound.lastIndexOf('/');
            this.gsettings.setRaw(compound.slice(0, slash), compound.slice(slash + 1), value);
        }
    }

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        this.applyThemes(appearance, toolkits);
        this.applyFonts(appearance);
        // "default" keeps GNOME Shell dark; only "prefer-light" makes the shell itself light.
        if (!this.gsettings.setString(INTERFACE, 'color-scheme', toolkits.desktopColorScheme))
            this.gsettings.setString(INTERFACE, 'color-scheme', 'default');
        this.gsettings.setString(INTERFACE, 'accent-color', this.colorMath.nearestGnomeAccent(appearance.colors.accent));
    }

    applyThemes(appearance: Appearance, toolkits: ToolkitChoices): void {
        this.gsettings.setString(INTERFACE, 'gtk-theme', toolkits.liveGtkTheme);
        if (appearance.icons.theme)
            this.gsettings.setString(INTERFACE, 'icon-theme', appearance.icons.theme);
        if (appearance.cursors.theme)
            this.gsettings.setString(INTERFACE, 'cursor-theme', appearance.cursors.theme);
        this.gsettings.setNumber(INTERFACE, 'cursor-size', appearance.cursors.size, 'integer');
    }

    applyFonts(appearance: Appearance): void {
        const fonts = appearance.fonts;
        this.gsettings.setString(INTERFACE, 'font-name', this.fontFormatter.gtk(fonts.interface));
        this.gsettings.setString(INTERFACE, 'document-font-name', this.fontFormatter.gtk(fonts.document));
        this.gsettings.setString(INTERFACE, 'monospace-font-name', this.fontFormatter.gtk(fonts.monospace));
        this.gsettings.setString(WM, 'titlebar-font', this.fontFormatter.gtk(fonts.windowTitle));
        this.gsettings.setNumber(INTERFACE, 'text-scaling-factor', Math.round(fonts.scaling * 100) / 100, 'double');
        this.gsettings.setString(INTERFACE, 'font-antialiasing', fonts.antialiasing);
        this.gsettings.setString(INTERFACE, 'font-hinting', fonts.hinting);
        this.gsettings.setString(INTERFACE, 'font-rgba-order', 'rgb');
    }
}
