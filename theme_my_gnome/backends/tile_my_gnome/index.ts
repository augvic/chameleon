import type { ExtensionSettingsStore } from '../../environment/index.js';
import type { Appearance } from '../../models/index.js';
import { DEFAULT_ANGLE } from '../../palette/index.js';
import type { BorderGradient } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';

const BORDER_KEYS = ['active-border', 'inactive-border', 'border-radius', 'border-radius-auto'];

/** Window border colors and rounding delegated to Tile My GNOME. */
export class TileMyGnome implements Backend {
    readonly key = 'tile_my_gnome';
    /** Backups made before the extension was renamed from Tiling My GNOME (same settings, same keys). */
    readonly legacyKeys = ['tiling_my_gnome'];
    readonly label = 'Tile My GNOME';
    readonly description = 'Window border colors and corner radius applied by the Tile My GNOME extension.';

    constructor(private readonly tileSettings: ExtensionSettingsStore, private readonly borderGradient: BorderGradient) {}

    isAvailable(): boolean {
        return this.tileSettings.isAvailable();
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        const snapshot: Record<string, string> = {};
        for (const key of BORDER_KEYS) {
            const value = this.tileSettings.get(key);
            if (value !== null)
                snapshot[key] = value;
        }
        return snapshot;
    }

    restoreSettings(values: Readonly<Record<string, string>>): void {
        for (const key of BORDER_KEYS)
            if (key in values)
                this.tileSettings.setRaw(key, values[key]!);
    }

    apply(appearance: Appearance): void {
        this.applyBorder('active-border', appearance.windowBorders.focused);
        this.applyBorder('inactive-border', appearance.windowBorders.unfocused);
        this.tileSettings.setRaw('border-radius', String(appearance.windowBorders.radius));
        this.tileSettings.setRaw('border-radius-auto', 'false');
    }

    /** The gradient angle is not part of a profile: the extension's own angle is kept (it usually rotates it). */
    applyBorder(key: string, colors: readonly string[]): void {
        if (colors.length === 0)
            return;
        const current = this.borderGradient.parse(this.tileSettings.getString(key) ?? '');
        this.tileSettings.setString(key, this.borderGradient.format(colors, current?.angle ?? DEFAULT_ANGLE));
    }
}
