import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { Composition } from '../../../composition/index.js';
import { choiceRow, draftPage } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _, N_ } from '../../../translation/index.js';

const REOPEN_CHOICES = [['ask', N_('Ask each time')], ['always', N_('Always')], ['never', N_('Never')]] as const;

/** How Theme My GNOME itself behaves: the quick switcher's shortcut, what switching may do, and the login screen. */
export function settingsPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Settings'), 'theme-my-gnome-settings-symbolic');
    const { actions, preferences } = root;

    const switching = new Adw.PreferencesGroup({ title: _('Quick Switch'), description: _('Press the shortcut to switch profiles, like Alt+Tab; press it again to move on.') });
    const quick = preferences.quickSwitch();
    const enabled = new Adw.SwitchRow({ title: _('Switch with a shortcut'), active: quick.enabled });
    const shortcut = new Adw.EntryRow({ title: _('Shortcut'), text: quick.shortcut, show_apply_button: true, sensitive: quick.enabled });
    const saveShortcut = () => {
        const [valid] = Gtk.accelerator_parse(shortcut.text);
        if (!valid && shortcut.text) {
            context.toast(_('That is not a shortcut GNOME understands, such as <Super><Alt>p.'));
            return;
        }
        preferences.setQuickSwitch(enabled.active, shortcut.text);
        shortcut.sensitive = enabled.active;
    };
    enabled.connect('notify::active', saveShortcut);
    shortcut.connect('apply', saveShortcut);
    switching.add(enabled);
    switching.add(shortcut);
    switching.add(choiceRow(_('Reopen apps'), REOPEN_CHOICES.map(([value, label]) => [value, _(label)] as const), preferences.reopenApps(), choice => preferences.setReopenApps(choice as 'ask' | 'always' | 'never'),
        _('Apps that only show a new look once they start again')));
    page.add(switching);

    if (root.displayManager.supportsAppearance) {
        const login = new Adw.PreferencesGroup({ title: _('Login Screen'), description: _('The login screen takes the look too, which needs the administrator password.') });
        const unattended = new Adw.SwitchRow({ title: _('Update without asking for the password'), subtitle: _('Asks for it once, to allow this'), active: preferences.loginScreenUnattended() });
        unattended.connect('notify::active', () => {
            if (unattended.active === preferences.loginScreenUnattended())
                return;
            if (context.attempt(() => actions.allowUnattendedLoginScreen.execute(unattended.active)) === undefined)
                unattended.active = preferences.loginScreenUnattended();
        });
        login.add(unattended);
        page.add(login);
    }

    return page;
}
