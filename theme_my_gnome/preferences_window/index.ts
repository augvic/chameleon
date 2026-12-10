import Adw from 'gi://Adw';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk';

import type { Composition } from '../composition/index.js';
import { SafeError } from '../errors/index.js';
import type { Logger } from '../logger/index.js';
import type { Appearance } from '../models/index.js';
import { offerAddOns } from './add_on_prompt/index.js';
import { Draft } from './draft/index.js';
import type { PageContext } from './page_kit/index.js';
import * as pages from './pages/index.js';
import { ShellClient } from './shell_client/index.js';
import { Thumbnails } from './thumbnails/index.js';
import { _ } from '../translation/index.js';

/**
 * Theme My GNOME's window: one page per part of the look, all editing one draft that reaches the desktop only when
 * applied, through GNOME Shell, behind its dark screen.
 */
export function fillWindow(window: Adw.PreferencesWindow, root: Composition, logger: Logger, directory: string): void {
    // The pages' own icons, which no icon theme has.
    Gtk.IconTheme.get_for_display(window.get_display()).add_search_path(`${directory}/icons`);
    const { actions, preferences, codec } = root;
    const shell = new ShellClient();
    const draft = new Draft(root.appearances, initialLook(root, logger));
    let applying = false;
    let refreshBackups = () => {};
    const context: PageContext = {
        draft,
        window,
        toast: message => window.add_toast(new Adw.Toast({ title: message, timeout: 4 })),
        attempt: action => {
            try {
                return action();
            } catch (error) {
                if (!(error instanceof SafeError))
                    logger.error('An action failed', error);
                context.toast(error instanceof Error ? error.message : String(error));
                return undefined;
            }
        },
        apply: () => {
            if (applying)
                return;
            applying = true;
            const applied = root.appearances.copy(draft.appearance);
            shell.apply(codec.dumps(applied)).then(reply => {
                if ('cancelled' in reply) {
                    context.toast(_('Nothing was applied'));
                    return;
                }
                draft.markApplied();
                refreshBackups();
                const failures = reply.results.filter(result => !result.succeeded);
                if (failures.length === 0) {
                    context.toast(_('Applied. Apps not reopened show it once they start again.'));
                    return;
                }
                const dialog = new Adw.AlertDialog({
                    heading: _('Applied, with problems'),
                    body: failures.map(failure => `${failure.label}: ${failure.message}`).join('\n\n'),
                });
                dialog.add_response('close', _('Close'));
                dialog.present(window);
            }).catch(error => {
                logger.error('Applying failed', error);
                context.toast(error instanceof Error ? error.message : String(error));
            }).finally(() => {
                applying = false;
            });
        },
    };

    const backups = pages.backupsPage(context, root);
    refreshBackups = backups.refresh;
    for (const page of [
        pages.colorSchemesPage(context, root), pages.accentPage(context), pages.wallpaperPage(context, root, new Thumbnails(GLib.get_user_cache_dir(), pages.THUMBNAIL_WIDTH * 2, pages.THUMBNAIL_HEIGHT * 2)), pages.windowBordersPage(context, root),
        pages.iconsPage(context, root), pages.cursorsPage(context, root), pages.fontsPage(context), pages.dialogsPage(context, root),
        pages.profilesPage(context, root), backups.page,
    ])
        window.add(page);
    window.set_default_size(1040, 780);
    window.search_enabled = false;
    // Once the window is up, so the question is not lost behind it.
    const shown = window.connect('map', () => {
        window.disconnect(shown);
        offerAddOns(context, root);
    });

    // The quick switcher applied a profile: the window shows it, unless the user is in the middle of changes.
    preferences.connectCurrentProfile(() => {
        if (draft.pending)
            return;
        const profile = actions.listProfiles.execute().find(entry => entry.path === preferences.currentProfile());
        const appearance = profile && context.attempt(() => actions.loadProfile.execute(profile));
        if (appearance)
            draft.replace(appearance, true);
    });
}

/** The profile in use, or else what the system wears now. */
function initialLook(root: Composition, logger: Logger): Appearance {
    const { actions, preferences } = root;
    const profile = actions.listProfiles.execute().find(entry => entry.path === preferences.currentProfile());
    try {
        if (profile !== undefined)
            return actions.loadProfile.execute(profile);
    } catch (error) {
        logger.error('The profile in use cannot be read', error);
    }
    try {
        return actions.captureAppearance.execute();
    } catch (error) {
        logger.error('The current look cannot be read', error);
        return root.appearances.create();
    }
}
