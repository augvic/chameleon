import Gettext from 'gettext';
import GLib from 'gi://GLib';
import System from 'system';

import { compose, extensionSettings } from './composition/index.js';
import type { Composition } from './composition/index.js';
import type { ProfileSummary, WorkerReplies, WorkerRequest } from './environment/index.js';
import { Logger } from './logger/index.js';
import type { Appearance, BackendResult } from './models/index.js';

const outcome = (result: BackendResult) => ({ target: result.target, label: result.label, succeeded: result.succeeded, message: result.message });

function summary(root: Composition, path: string, name: string, appearance: Appearance): ProfileSummary {
    const toolkits = root.synchronization.toolkits(appearance);
    return {
        path, name, wallpaper: appearance.wallpaper.desktop, accent: appearance.colors.accent,
        scheme: toolkits.palette?.name ?? toolkits.kdeColorScheme, dark: toolkits.gtkDark,
        look: JSON.stringify([appearance.themes.colorScheme, appearance.icons.theme, appearance.colors.accent.toLowerCase(), toolkits.gtkSchemeTheme]),
    };
}

function answer(root: Composition, request: WorkerRequest): WorkerReplies[WorkerRequest['command']] {
    switch (request.command) {
    case 'describe':
        return {
            profiles: root.actions.listProfiles.execute().flatMap(entry => {
                try {
                    return [summary(root, entry.path, entry.name, root.actions.loadProfile.execute(entry))];
                } catch (error) {
                    printerr(`Skipping unreadable profile ${entry.path}: ${error instanceof Error ? error.message : String(error)}`);
                    return [];
                }
            }),
        };
    case 'migrate':
        // Chameleon's first: its profiles may name Kvantum schemes too.
        return { done: root.actions.migrateFromChameleon.execute(), kvantum: root.actions.migrateKvantumSchemes.execute() };
    case 'summarize': {
        const appearance = root.codec.loads(request.profile);
        return { profile: summary(root, '', appearance.name, appearance) };
    }
    case 'apply': {
        const appearance = root.codec.loads(request.profile);
        const report = root.actions.applyAppearance.execute(appearance, new Set(request.skipping));
        return {
            results: report.results.map(outcome), backupIdentifier: report.backupIdentifier, shellStylesheet: root.shellStyles.requested,
            shellBlur: root.blurStyle.look(root.synchronization.toolkits(appearance).palette),
        };
    }
    case 'login-screen-needs-password':
        return { needsPassword: root.actions.updateLoginScreen.needsPassword(root.codec.loads(request.profile)) };
    case 'update-login-screen':
        return { result: outcome(root.actions.updateLoginScreen.execute(root.codec.loads(request.profile))) };
    case 'build-qt-theme': {
        // After a Qt update the library is built again, so Qt apps keep their look without a look being applied.
        const builder = root.qtThemeBuilder;
        if (!builder.canBuild() || builder.isUpToDate() || builder.pluginPaths().length === 0)
            return { built: false };
        builder.ensure();
        return { built: true };
    }
    }
}

/**
 * Composition root of the worker: a separate gjs process GNOME Shell starts for each request, building every target
 * once and answering with one line of JSON on stdout.
 */
try {
    const directory = GLib.path_get_dirname(GLib.filename_from_uri(import.meta.url)[0]);
    // What the worker reports is shown to the user, so it speaks their language too.
    Gettext.bindtextdomain('theme-my-gnome', `${directory}/locale`);
    const request = JSON.parse(System.programArgs[0] ?? '') as WorkerRequest;
    const root = compose(directory, extensionSettings(directory), new Logger('theme-my-gnome-worker'));
    print(JSON.stringify({ ok: true, value: answer(root, request) }));
} catch (error) {
    printerr(error instanceof Error ? `${error.message}\n${error.stack ?? ''}` : String(error));
    print(JSON.stringify({ ok: false, error: error instanceof Error ? error.message : String(error) }));
}
