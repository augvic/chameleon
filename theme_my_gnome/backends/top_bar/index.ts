import type { ExtensionSettingsStore } from '../../environment/index.js';
import type { Appearance } from '../../models/index.js';
import type { Backend } from '../backend/index.js';

const EXTENSION = 'org.gnome.shell.extensions.theme-my-gnome';
export const TOP_BAR_FLOATING = 'top-bar-floating';
export const TOP_BAR_RADIUS = 'top-bar-radius';
export const TOP_BAR_HEIGHT = 'top-bar-height';
export const TOP_BAR_ISLANDS = 'top-bar-islands';
const KEYS = [TOP_BAR_FLOATING, TOP_BAR_RADIUS, TOP_BAR_HEIGHT, TOP_BAR_ISLANDS];

/** GNOME Shell's top bar, shaped live by this extension from its own settings. */
export class TopBar implements Backend {
    readonly key = 'top_bar';
    readonly label = 'Top bar';
    readonly description = 'GNOME Shell’s top bar: floating, its corners, its height and floating islands.';

    constructor(private readonly ownSettings: ExtensionSettingsStore) {}

    isAvailable(): boolean {
        return this.ownSettings.isAvailable();
    }

    managedFiles(): string[] {
        return [];
    }

    snapshotSettings(): Record<string, string> {
        const result: Record<string, string> = {};
        for (const key of KEYS) {
            const value = this.ownSettings.get(key);
            if (value !== null)
                result[`${EXTENSION}/${key}`] = value;
        }
        return result;
    }

    restoreSettings(values: Readonly<Record<string, string>>): void {
        for (const [compound, value] of Object.entries(values)) {
            const slash = compound.lastIndexOf('/');
            if (compound.slice(0, slash) === EXTENSION && KEYS.includes(compound.slice(slash + 1)))
                this.ownSettings.setRaw(compound.slice(slash + 1), value);
        }
    }

    apply(appearance: Appearance): void {
        this.ownSettings.setRaw(TOP_BAR_FLOATING, String(appearance.topBar.floating));
        this.ownSettings.setRaw(TOP_BAR_RADIUS, String(appearance.topBar.radius));
        this.ownSettings.setRaw(TOP_BAR_HEIGHT, String(appearance.topBar.height));
        this.ownSettings.setRaw(TOP_BAR_ISLANDS, String(appearance.topBar.islands));
    }
}
