import Adw from 'gi://Adw';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk';

import type { Composition } from '../../../composition/index.js';
import type { BackupEntry } from '../../../models/index.js';
import { refill } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';

/** Copies of the configuration, taken before every apply and on request, with the original always kept. */
export function backupsPage(context: PageContext, root: Composition): { page: Adw.PreferencesPage; refresh: () => void } {
    const page = new Adw.PreferencesPage({ title: 'Backups', icon_name: 'theme-my-gnome-backups-symbolic' });
    const { actions } = root;
    const group = new Adw.PreferencesGroup({ title: 'Backups', description: 'One is taken before each apply; the newest fifteen are kept, and the original always.' });
    const create = new Gtk.Button({ icon_name: 'list-add-symbolic', tooltip_text: 'Back up now', css_classes: ['flat'], valign: Gtk.Align.CENTER });
    create.connect('clicked', () => {
        if (context.attempt(() => actions.createBackup.execute('Saved by hand')) !== undefined)
            refresh();
    });
    group.header_suffix = create;
    page.add(group);
    let rows: Gtk.Widget[] = [];
    const when = (createdAt: string) => GLib.DateTime.new_from_iso8601(createdAt, GLib.TimeZone.new_local())?.format('%x %X') ?? createdAt;
    const row = (backup: BackupEntry): Adw.ActionRow => {
        const action = new Adw.ActionRow({ title: backup.isOriginal ? 'Original configuration' : backup.label, subtitle: when(backup.createdAt) });
        const restore = new Gtk.Button({ label: 'Restore', valign: Gtk.Align.CENTER });
        restore.connect('clicked', () => {
            const dialog = new Adw.AlertDialog({ heading: 'Restore this backup?', body: 'Every file and setting it kept is put back. Apps may need to start again to show it.' });
            dialog.add_response('cancel', 'Cancel');
            dialog.add_response('restore', 'Restore');
            dialog.set_response_appearance('restore', Adw.ResponseAppearance.SUGGESTED);
            dialog.connect('response', (_dialog, response) => {
                if (response === 'restore' && context.attempt(() => actions.restoreBackup.execute(backup.identifier)) !== undefined) {
                    const captured = context.attempt(() => actions.captureAppearance.execute());
                    if (captured !== undefined)
                        context.draft.replace(captured, true);
                    context.toast('Backup restored');
                }
            });
            dialog.present(context.window);
        });
        action.add_suffix(restore);
        if (!backup.isOriginal) {
            const remove = new Gtk.Button({ icon_name: 'user-trash-symbolic', tooltip_text: 'Delete', css_classes: ['flat'], valign: Gtk.Align.CENTER });
            remove.connect('clicked', () => {
                context.attempt(() => actions.deleteBackup.execute(backup.identifier));
                refresh();
            });
            action.add_suffix(remove);
        }
        return action;
    };
    const refresh = () => {
        const backups = actions.listBackups.execute().reverse();
        rows = refill(group, backups.length > 0 ? backups.map(row) : [new Adw.ActionRow({ title: 'No backups yet', sensitive: false })], rows);
    };
    refresh();
    return { page, refresh };
}
