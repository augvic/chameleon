import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

/**
 * GSettings keys read and written as GVariant text ("'Adwaita'", "24", "@as []"), the form `gsettings get` prints:
 * backups and snapshots store values this way, Chameleon's included.
 */
export interface SettingsStore {
    hasKey(schema: string, key: string): boolean;
    get(schema: string, key: string): string | null;
    getString(schema: string, key: string): string | null;
    /** Writes only real changes: every write makes listeners such as GNOME Shell reload, and some animate it. */
    setRaw(schema: string, key: string, serializedValue: string): boolean;
    setString(schema: string, key: string, value: string): boolean;
    setNumber(schema: string, key: string, value: number, kind: 'integer' | 'double'): boolean;
    /** Several keys of one schema in one transaction, so listeners react once instead of once per key. */
    setTogether(schema: string, values: Readonly<Record<string, string>>): boolean;
    serializeString(value: string): string;
}

/** GNOME's settings, through Gio. Schemas that are not installed read as missing and are never written. */
export class GSettings implements SettingsStore {
    private readonly settings = new Map<string, Gio.Settings | null>();

    hasKey(schema: string, key: string): boolean {
        return this.open(schema)?.settings_schema.has_key(key) ?? false;
    }

    get(schema: string, key: string): string | null {
        const settings = this.open(schema);
        return settings !== null && settings.settings_schema.has_key(key) ? settings.get_value(key).print(false) : null;
    }

    getString(schema: string, key: string): string | null {
        const settings = this.open(schema);
        return settings !== null && settings.settings_schema.has_key(key) ? settings.get_string(key) : null;
    }

    setRaw(schema: string, key: string, serializedValue: string): boolean {
        const settings = this.open(schema);
        if (settings === null || !settings.settings_schema.has_key(key))
            return false;
        const value = this.parse(settings, key, serializedValue);
        if (value === null)
            return false;
        if (settings.get_value(key).equal(value))
            return true;
        return settings.set_value(key, value);
    }

    setString(schema: string, key: string, value: string): boolean {
        return this.setRaw(schema, key, this.serializeString(value));
    }

    setNumber(schema: string, key: string, value: number, kind: 'integer' | 'double'): boolean {
        return this.setRaw(schema, key, kind === 'integer' ? String(Math.trunc(value)) : this.double(value));
    }

    setTogether(schema: string, values: Readonly<Record<string, string>>): boolean {
        const settings = this.open(schema);
        if (settings === null)
            return false;
        settings.delay();
        let written = true;
        for (const [key, text] of Object.entries(values)) {
            if (!settings.settings_schema.has_key(key))
                continue;
            const value = new GLib.Variant('s', text);
            if (!settings.get_value(key).equal(value))
                written = settings.set_value(key, value) && written;
        }
        settings.apply();
        return written;
    }

    serializeString(value: string): string {
        return `'${value.replaceAll('\\', '\\\\').replaceAll("'", "\\'")}'`;
    }

    /** A double as GVariant text always reads it: "1.0", "1.25". */
    double(value: number): string {
        return Number.isInteger(value) ? `${value}.0` : String(value);
    }

    private parse(settings: Gio.Settings, key: string, text: string): GLib.Variant | null {
        try {
            return GLib.Variant.parse(settings.settings_schema.get_key(key).get_value_type(), text, null, null);
        } catch {
            return null;
        }
    }

    private open(schema: string): Gio.Settings | null {
        if (!this.settings.has(schema)) {
            const found = Gio.SettingsSchemaSource.get_default()?.lookup(schema, true) ?? null;
            this.settings.set(schema, found === null ? null : new Gio.Settings({ settings_schema: found }));
        }
        return this.settings.get(schema)!;
    }
}
