import Gettext from 'gettext';
import Gio from 'gi://Gio';

/**
 * Theme My GNOME's translations, the same in GNOME Shell, the preferences window and the worker. By default GNOME's
 * own gettext gives the system language (GNOME binds the extension's domain, from metadata.json, to its locale
 * folder); a language picked in the settings is read from its compiled catalog instead, leaving the rest of GNOME in
 * its own language.
 */
const DOMAIN = 'theme-my-gnome';
const domain = Gettext.domain(DOMAIN);

/** Interface languages shipped with the extension, as in the other My GNOME extensions; '' follows the system. */
export const LANGUAGES = ['', 'en', 'pt_BR', 'pt', 'es', 'fr', 'it', 'ru'] as const;
/** The settings key the interface language is kept in. */
export const LANGUAGE_KEY = 'language';

/** Magic number at the start of every compiled gettext catalog (.mo). */
const MO_MAGIC = 0x950412de;

/** Each original text with its translations: one, or one per plural form. */
let catalog: Map<string, string[]> | null = null;
let pluralForm: (count: number) => number = count => (count === 1 ? 0 : 1);

/** Which plural form a count takes in a language, as its catalog's Plural-Forms says. */
function pluralRule(code: string): (count: number) => number {
    switch (code) {
    case 'pt_BR':
    case 'fr':
        return count => (count > 1 ? 1 : 0);
    case 'ru':
        return count => (count % 10 === 1 && count % 100 !== 11 ? 0
            : count % 10 >= 2 && count % 10 <= 4 && (count % 100 < 10 || count % 100 >= 20) ? 1 : 2);
    default:
        return count => (count === 1 ? 0 : 1);
    }
}

/** Reads a .mo file: GNU gettext's binary catalog, a header and two tables of offsets. */
function load(path: string): Map<string, string[]> | null {
    let bytes: Uint8Array;
    try {
        [, bytes] = Gio.File.new_for_path(path).load_contents(null);
    } catch {
        return null;
    }
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const littleEndian = view.getUint32(0, true) === MO_MAGIC;
    if (!littleEndian && view.getUint32(0, false) !== MO_MAGIC)
        return null;
    const count = view.getUint32(8, littleEndian);
    const originals = view.getUint32(12, littleEndian);
    const translations = view.getUint32(16, littleEndian);
    const decoder = new TextDecoder('utf-8');
    const read = (table: number, index: number): string => {
        const length = view.getUint32(table + index * 8, littleEndian);
        const offset = view.getUint32(table + index * 8 + 4, littleEndian);
        return decoder.decode(bytes.subarray(offset, offset + length));
    };
    const loaded = new Map<string, string[]>();
    for (let index = 0; index < count; index++) {
        // A plural entry holds "singular\0plural", and its forms the same way.
        const original = read(originals, index).split('\0')[0] ?? '';
        const forms = read(translations, index).split('\0');
        if (original !== '' && forms.some(form => form !== ''))
            loaded.set(original, forms);
    }
    return loaded;
}

/**
 * Speaks the language picked in the settings: '' the system's, 'en' the English texts, any other the catalog in
 * `<locale>/<code>/LC_MESSAGES/theme-my-gnome.mo`.
 */
export function useLanguage(localeDirectory: string, code: string): void {
    pluralForm = pluralRule(code);
    if (code === '' || !(LANGUAGES as readonly string[]).includes(code)) {
        catalog = null;
        pluralForm = pluralRule('en');
        return;
    }
    catalog = code === 'en' ? new Map() : load(`${localeDirectory}/${code}/LC_MESSAGES/${DOMAIN}.mo`) ?? new Map();
}

/** The text in the user's language. */
export function _(message: string): string {
    if (catalog === null)
        return domain.gettext(message);
    return catalog.get(message)?.[0] || message;
}

/** The singular or plural text for a count, in the user's language. */
export function ngettext(singular: string, plural: string, count: number): string {
    if (catalog === null)
        return domain.ngettext(singular, plural, count);
    const form = pluralForm(count);
    return catalog.get(singular)?.[form] || (count === 1 ? singular : plural);
}

/**
 * Marks text for translation where it is defined (tables built when a module loads, before translations are bound);
 * it is translated with _() where it is shown.
 */
export function N_(message: string): string {
    return message;
}

/** Fills each %s in a translated text, in order, so translators can move them. */
export function format(template: string, ...values: readonly (string | number)[]): string {
    let index = 0;
    return template.replace(/%s/g, () => String(values[index++] ?? ''));
}
