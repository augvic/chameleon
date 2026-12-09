import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { SaveCustomScheme } from '../../../../actions/index.js';
import type { CustomScheme } from '../../../../models/index.js';
import { colorButton } from '../../../page_kit/index.js';
import type { PageContext } from '../../../page_kit/index.js';
import { _ } from '../../../../translation/index.js';

const STARTING_SCHEME = { background: '#10202a', surface: '#162c38', header: '#0b1820', text: '#e6f2f5' };

/**
 * Designs a color scheme once for GTK and Qt: four colors, and how translucent windows are and how strongly the
 * desktop behind them is blurred.
 */
export function openSchemeEditor(context: PageContext, saveCustomScheme: SaveCustomScheme, editing: CustomScheme | null, saved: (scheme: CustomScheme) => void): void {
    const values = { name: editing?.name ?? '', ...(editing ?? STARTING_SCHEME), opacity: editing?.opacity ?? 100, blur: editing?.blur ?? 0 };
    const page = new Adw.PreferencesPage();
    const naming = new Adw.PreferencesGroup();
    const name = new Adw.EntryRow({ title: _('Name'), text: values.name });
    name.connect('changed', () => {
        values.name = name.text;
    });
    naming.add(name);
    page.add(naming);
    const colors = new Adw.PreferencesGroup({ title: _('Colors'), description: _('The accent color is chosen apart, for every scheme.') });
    for (const [key, title, subtitle] of [
        ['background', _('Window background'), _('Behind everything in a window')],
        ['surface', _('Content'), _('Lists, text fields and views')],
        ['header', _('Header bars'), _('Title bars and toolbars')],
        ['text', _('Text'), _('Must stand out against the background')],
    ] as const) {
        const row = new Adw.ActionRow({ title, subtitle });
        row.add_suffix(colorButton(values[key], color => {
            values[key] = color;
        }));
        colors.add(row);
    }
    page.add(colors);
    const glass = new Adw.PreferencesGroup({ title: _('Translucency'), description: _('Backgrounds let the desktop show through; text always stays solid.') });
    for (const [key, title, minimum] of [['opacity', _('Opacity'), 30], ['blur', _('Blur'), 0]] as const) {
        const row = new Adw.SpinRow({ title, adjustment: new Gtk.Adjustment({ lower: minimum, upper: 100, step_increment: 5, page_increment: 10, value: values[key] }) });
        row.connect('notify::value', () => {
            values[key] = Math.round(row.value);
        });
        glass.add(row);
    }
    page.add(glass);

    const dialog = new Adw.Dialog({ title: editing ? _('Edit Color Scheme') : _('New Color Scheme'), content_width: 460, content_height: 640 });
    const header = new Adw.HeaderBar();
    const save = new Gtk.Button({ label: _('Save'), css_classes: ['suggested-action'] });
    save.connect('clicked', () => {
        const scheme = context.attempt(() => saveCustomScheme.execute(values, editing));
        if (scheme === undefined)
            return;
        dialog.close();
        saved(scheme);
    });
    header.pack_end(save);
    const view = new Adw.ToolbarView({ content: page });
    view.add_top_bar(header);
    dialog.child = view;
    dialog.present(context.window);
}
