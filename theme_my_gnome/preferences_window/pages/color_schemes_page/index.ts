import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { Composition } from '../../../composition/index.js';
import type { ColorSchemeEntry } from '../../../models/index.js';
import { draftPage, refill, swatch } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { openSchemeEditor } from './scheme_editor/index.js';
import { _, N_ } from '../../../translation/index.js';

const KIND_LABELS = { adwaita: N_('GNOME'), kde: N_('KDE color scheme'), kvantum: N_('Kvantum theme'), custom: N_('Your own scheme') } as const;

/** One color scheme for the whole desktop: it dresses GTK and Qt apps alike and decides light or dark. */
export function colorSchemesPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Color Schemes'), 'theme-my-gnome-schemes-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Color Scheme'), description: _('GTK and Qt apps share it; its background decides light or dark.') });
    const create = new Gtk.Button({ icon_name: 'list-add-symbolic', tooltip_text: _('New color scheme'), css_classes: ['flat'], valign: Gtk.Align.CENTER });
    create.connect('clicked', () => openSchemeEditor(context, root.actions.saveCustomScheme, null, scheme => choose(scheme.identifier)));
    group.header_suffix = create;
    page.add(group);
    let rows: Gtk.Widget[] = [];

    const choose = (identifier: string) => {
        context.draft.edit(appearance => {
            appearance.themes.colorScheme = identifier;
        });
        refresh();
    };
    const row = (entry: ColorSchemeEntry, leader: Gtk.CheckButton | null): [Adw.ActionRow, Gtk.CheckButton] => {
        const action = new Adw.ActionRow({ title: entry.name, subtitle: [_(KIND_LABELS[entry.kind]), entry.dark ? _('Dark') : _('Light'), ...(entry.colors.translucent ? [_('Translucent')] : [])].join(' · ') });
        const check = new Gtk.CheckButton({ active: entry.identifier === context.draft.appearance.themes.colorScheme, valign: Gtk.Align.CENTER });
        if (leader !== null)
            check.set_group(leader);
        check.connect('toggled', () => {
            if (check.active && entry.identifier !== context.draft.appearance.themes.colorScheme)
                choose(entry.identifier);
        });
        action.add_prefix(check);
        action.activatable_widget = check;
        const swatches = new Gtk.Box({ spacing: 4, valign: Gtk.Align.CENTER });
        for (const color of [entry.colors.background, entry.colors.surface, entry.colors.header, entry.colors.text])
            swatches.append(swatch(color, 16));
        action.add_suffix(swatches);
        if (entry.isCustom) {
            const custom = root.catalogs.customSchemes.find(entry.identifier);
            const edit = new Gtk.Button({ icon_name: 'document-edit-symbolic', tooltip_text: _('Edit'), css_classes: ['flat'], valign: Gtk.Align.CENTER });
            edit.connect('clicked', () => openSchemeEditor(context, root.actions.saveCustomScheme, custom, scheme => choose(scheme.identifier)));
            const remove = new Gtk.Button({ icon_name: 'user-trash-symbolic', tooltip_text: _('Delete'), css_classes: ['flat'], valign: Gtk.Align.CENTER });
            remove.connect('clicked', () => {
                if (custom !== null)
                    context.attempt(() => root.actions.deleteCustomScheme.execute(custom));
                refresh();
            });
            action.add_suffix(edit);
            action.add_suffix(remove);
        }
        return [action, check];
    };
    const refresh = () => {
        let leader: Gtk.CheckButton | null = null;
        const built: Gtk.Widget[] = [];
        for (const entry of root.catalogs.colorSchemes.available()) {
            const [action, check] = row(entry, leader);
            leader ??= check;
            built.push(action);
        }
        rows = refill(group, built, rows);
    };
    context.draft.connect('replaced', refresh);
    refresh();
    return page;
}
