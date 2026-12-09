import Adw from 'gi://Adw';

import type { Composition } from '../../../composition/index.js';
import { choiceRow, draftPage } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** The cursor theme and its size, used by GNOME, GTK, Qt and apps alike. */
export function cursorsPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Cursors'), 'theme-my-gnome-cursors-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Cursor'), description: _('Every app, Qt and Flatpak included, uses the same cursor.') });
    let rows: Adw.ComboRow[] = [];
    const refresh = () => {
        for (const row of rows)
            group.remove(row);
        const cursors = context.draft.appearance.cursors;
        const themes = root.catalogs.cursorThemes.available().map(theme => [theme.name, theme.name] as const);
        const theme = choiceRow(_('Theme'), themes, cursors.theme, name => {
            context.draft.edit(appearance => {
                appearance.cursors.theme = name;
            });
            refresh();
        });
        const sizes = [...new Set([...root.catalogs.cursorThemes.sizes(cursors.theme), cursors.size])].sort((a, b) => a - b).map(size => [String(size), `${size} px`] as const);
        const size = choiceRow(_('Size'), sizes, String(cursors.size), value => context.draft.edit(appearance => {
            appearance.cursors.size = Number(value);
        }));
        rows = [theme, size];
        rows.forEach(row => group.add(row));
    };
    refresh();
    page.add(group);
    context.draft.connect('replaced', refresh);
    return page;
}
