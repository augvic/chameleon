import Adw from 'gi://Adw';

import type { Composition } from '../../../composition/index.js';
import { choiceRow, draftPage } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _, format } from '../../../translation/index.js';

/** Which toolkit draws the open and save dialogs apps ask the desktop for. */
export function dialogsPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Dialogs'), 'theme-my-gnome-dialogs-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('File Dialogs'), description: _('Apps that ask the desktop for their open and save dialogs, Flatpaks included, get them from here.') });
    const backends = root.catalogs.portalBackends;
    let row: Adw.ComboRow | null = null;
    const refresh = () => {
        if (row !== null)
            group.remove(row);
        const choices = [['', format(_("GNOME's default (%s)"), backends.systemDefaultLabel())] as const, ...backends.dialogProviders().map(backend => [backend.name, backends.label(backend.name)] as const)];
        row = choiceRow(_('Drawn by'), choices, context.draft.appearance.portals.default, name => context.draft.edit(appearance => {
            appearance.portals.default = name;
        }));
        group.add(row);
    };
    refresh();
    page.add(group);
    context.draft.connect('replaced', refresh);
    return page;
}
