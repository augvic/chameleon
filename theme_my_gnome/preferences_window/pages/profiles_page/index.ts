import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { Composition } from '../../../composition/index.js';
import type { ProfileEntry } from '../../../models/index.js';
import { choiceRow, draftPage, refill } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _, N_, format } from '../../../translation/index.js';

const REOPEN_CHOICES = [['ask', N_('Ask each time')], ['always', N_('Always')], ['never', N_('Never')]] as const;

/** Saved looks to switch between, the quick switcher's shortcut, and what switching may do. */
export function profilesPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Profiles'), 'theme-my-gnome-profiles-symbolic');
    const { actions, preferences } = root;

    const current = new Adw.PreferencesGroup({ title: _('This Look'), description: _('Save it to switch to it later with the shortcut.') });
    const name = new Adw.EntryRow({ title: _('Name'), text: context.draft.appearance.name, show_apply_button: true });
    name.connect('apply', () => context.draft.edit(appearance => {
        appearance.name = name.text.trim() || 'Untitled';
    }));
    const save = new Gtk.Button({ label: _('Save'), valign: Gtk.Align.CENTER, css_classes: ['suggested-action'] });
    save.connect('clicked', () => {
        context.draft.edit(appearance => {
            appearance.name = name.text.trim();
        });
        if (context.attempt(() => actions.saveProfile.execute(context.draft.appearance)) !== undefined) {
            context.toast(format(_('Saved “%s”'), context.draft.appearance.name));
            refresh();
        }
    });
    name.add_suffix(save);
    current.add(name);
    const read = new Adw.ButtonRow({ title: _('Read the Current System'), start_icon_name: 'view-refresh-symbolic' });
    read.connect('activated', () => {
        const captured = context.attempt(() => actions.captureAppearance.execute());
        if (captured !== undefined) {
            context.draft.replace(captured, true);
            context.toast(_('Loaded what the system uses now'));
        }
    });
    current.add(read);
    page.add(current);

    const saved = new Adw.PreferencesGroup({ title: _('Saved Profiles') });
    const importButton = new Gtk.Button({ icon_name: 'document-open-symbolic', tooltip_text: _('Import a profile'), css_classes: ['flat'], valign: Gtk.Align.CENTER });
    importButton.connect('clicked', () => new Gtk.FileDialog({ title: _('Import a Profile') }).open(context.window, null, (dialog, result) => {
        try {
            const path = dialog!.open_finish(result)?.get_path();
            if (path && context.attempt(() => actions.importProfile.execute(path)) !== undefined)
                refresh();
        } catch {
            // Cancelled.
        }
    }));
    saved.header_suffix = importButton;
    page.add(saved);
    let rows: Gtk.Widget[] = [];
    const row = (profile: ProfileEntry): Adw.ActionRow => {
        const action = new Adw.ActionRow({ title: profile.name, subtitle: profile.path === preferences.currentProfile() ? _('In use') : '' });
        const buttons: [string, string, () => void][] = [
            ['document-edit-symbolic', _('Load to edit or apply'), () => {
                const appearance = context.attempt(() => actions.loadProfile.execute(profile));
                if (appearance !== undefined)
                    context.draft.replace(appearance);
            }],
            ['document-save-as-symbolic', _('Export'), () => new Gtk.FileDialog({ title: _('Export the Profile'), initial_name: `${profile.name}.json` }).save(context.window, null, (dialog, result) => {
                try {
                    const path = dialog!.save_finish(result)?.get_path();
                    const appearance = context.attempt(() => actions.loadProfile.execute(profile));
                    if (path && appearance !== undefined && context.attempt(() => actions.exportProfile.execute(appearance, path)) !== undefined)
                        context.toast(format(_('Exported “%s”'), profile.name));
                } catch {
                    // Cancelled.
                }
            })],
            ['user-trash-symbolic', _('Delete'), () => {
                context.attempt(() => actions.deleteProfile.execute(profile));
                refresh();
            }],
        ];
        for (const [icon, tooltip, clicked] of buttons) {
            const button = new Gtk.Button({ icon_name: icon, tooltip_text: tooltip, css_classes: ['flat'], valign: Gtk.Align.CENTER });
            button.connect('clicked', clicked);
            action.add_suffix(button);
        }
        return action;
    };
    const refresh = () => {
        const profiles = actions.listProfiles.execute();
        rows = refill(saved, profiles.length > 0 ? profiles.map(row) : [new Adw.ActionRow({ title: _('No profiles saved yet'), sensitive: false })], rows);
    };
    refresh();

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

    context.draft.connect('replaced', () => {
        name.text = context.draft.appearance.name;
        refresh();
    });
    preferences.connectCurrentProfile(refresh);
    return page;
}
