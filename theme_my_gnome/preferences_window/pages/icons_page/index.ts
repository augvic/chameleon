import Adw from 'gi://Adw';

import type { Composition } from '../../../composition/index.js';
import { choiceRow, draftPage } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** The icon theme, chosen as a family: its light or dark member follows the color scheme. */
export function iconsPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Icons'), 'theme-my-gnome-icons-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Icon Theme'), description: _('The light or dark version follows the color scheme; folders take the accent color.') });
    let row: Adw.ComboRow | null = null;
    const refresh = () => {
        if (row !== null)
            group.remove(row);
        const families = root.catalogs.iconFamilies.available().map(family => [family.name, family.name] as const);
        row = choiceRow(_('Theme'), families, context.draft.appearance.icons.theme, name => context.draft.edit(appearance => {
            appearance.icons.theme = name;
        }));
        group.add(row);
    };
    refresh();
    page.add(group);
    context.draft.connect('replaced', refresh);
    return page;
}
