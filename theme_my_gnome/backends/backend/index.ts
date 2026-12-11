import type { Appearance, ToolkitChoices } from '../../models/index.js';

/** One configuration target: a part of GNOME, a toolkit or an application that reads appearance settings. */
export interface Backend {
    readonly key: string;
    /** Keys this backend's settings were saved under in older backups, read when restoring them. */
    readonly legacyKeys?: readonly string[];
    readonly label: string;
    readonly description: string;
    isAvailable(): boolean;
    /** Files a backup keeps a copy of before the first change. */
    managedFiles(): string[];
    /** Settings (not files) a backup keeps, as text that restoreSettings takes back. */
    snapshotSettings(): Record<string, string>;
    restoreSettings(values: Readonly<Record<string, string>>): void;
    apply(appearance: Appearance, toolkits: ToolkitChoices): void;
}
