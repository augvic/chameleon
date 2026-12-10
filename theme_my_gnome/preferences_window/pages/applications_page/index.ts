import Adw from 'gi://Adw';

import type { PageContext } from '../../page_kit/index.js';
import { draftPage } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** App-grid sorting and Theme My GNOME's native, persistent GNOME Shell dock. */
export function applicationsPage(context: PageContext): Adw.PreferencesPage {
    const page = draftPage(context, _('Applications'), 'view-app-grid-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Applications'), description: _('Choose how GNOME shows your apps.') });
    const alphabetical = new Adw.SwitchRow({
        title: _('Menu in alphabetical order'),
        subtitle: _('Sort the app grid alphabetically and keep your previous arrangement to restore later.'),
        active: context.draft.appearance.applications.alphabeticalMenu,
    });
    alphabetical.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.alphabeticalMenu = alphabetical.active;
    }));
    const dock = new Adw.SwitchRow({
        title: _('Dash to Dock'),
        subtitle: _('Keep a dock with favorite and running apps visible on the desktop.'),
        active: context.draft.appearance.applications.dashToDock,
    });
    dock.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.dashToDock = dock.active;
    }));
    group.add(alphabetical);
    group.add(dock);
    page.add(group);
    context.draft.connect('changed', () => {
        alphabetical.active = context.draft.appearance.applications.alphabeticalMenu;
        dock.active = context.draft.appearance.applications.dashToDock;
    });
    return page;
}
