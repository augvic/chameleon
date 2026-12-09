import Gettext from 'gettext';

/**
 * Theme My GNOME's translations, the same in GNOME Shell and the preferences window: GNOME binds the extension's
 * gettext domain (from metadata.json) to its locale folder before either starts.
 */
const domain = Gettext.domain('theme-my-gnome');

/** The text in the user's language. */
export function _(message: string): string {
    return domain.gettext(message);
}

/** The singular or plural text for a count, in the user's language. */
export function ngettext(singular: string, plural: string, count: number): string {
    return domain.ngettext(singular, plural, count);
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
