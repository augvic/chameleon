import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import type { FileSystem } from '../file_system/index.js';

/** One GNOME Shell extension's settings, as GVariant text. */
export interface ExtensionSettingsStore {
    isAvailable(): boolean;
    get(key: string): string | null;
    getString(key: string): string | null;
    /** Writes only real changes: every write makes the extension restyle what it draws. */
    setRaw(key: string, serializedValue: string): boolean;
    setString(key: string, value: string): boolean;
}

/**
 * Reads and writes the settings of one GNOME Shell extension. Extensions installed for the user ship their schemas
 * inside their own folder, which GSettings does not search, so that folder is read when the schema is not
 * installed globally.
 */
export class ExtensionSettings implements ExtensionSettingsStore {
    private located = false;
    private settings: Gio.Settings | null = null;

    constructor(
        private readonly dataDirectories: readonly string[],
        private readonly uuid: string,
        private readonly schema: string,
        private readonly fileSystem: FileSystem,
    ) {}

    isAvailable(): boolean {
        return this.open() !== null;
    }

    get(key: string): string | null {
        const settings = this.open();
        return settings !== null && settings.settings_schema.has_key(key) ? settings.get_value(key).print(false) : null;
    }

    getString(key: string): string | null {
        const settings = this.open();
        return settings !== null && settings.settings_schema.has_key(key) ? settings.get_string(key) : null;
    }

    setRaw(key: string, serializedValue: string): boolean {
        const settings = this.open();
        if (settings === null || !settings.settings_schema.has_key(key))
            return false;
        let value;
        try {
            value = GLib.Variant.parse(settings.settings_schema.get_key(key).get_value_type(), serializedValue, null, null);
        } catch {
            return false;
        }
        return settings.get_value(key).equal(value) || settings.set_value(key, value);
    }

    setString(key: string, value: string): boolean {
        return this.setRaw(key, `'${value.replaceAll('\\', '\\\\').replaceAll("'", "\\'")}'`);
    }

    private open(): Gio.Settings | null {
        if (this.located)
            return this.settings;
        this.located = true;
        const system = Gio.SettingsSchemaSource.get_default();
        let found = system?.lookup(this.schema, true) ?? null;
        for (const directory of this.dataDirectories) {
            if (found !== null)
                break;
            const schemas = `${directory}/gnome-shell/extensions/${this.uuid}/schemas`;
            if (this.fileSystem.isFile(`${schemas}/gschemas.compiled`))
                found = Gio.SettingsSchemaSource.new_from_directory(schemas, system, false).lookup(this.schema, false);
        }
        this.settings = found === null ? null : new Gio.Settings({ settings_schema: found });
        return this.settings;
    }
}
