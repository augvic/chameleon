import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import type { ReopenApps } from '../../actions/index.js';
import type { Clock, FileSystem, ProfileSummary, WorkerClient, WorkerReplies } from '../../environment/index.js';
import type { Logger } from '../../logger/index.js';
import type { Preferences } from '../../preferences/index.js';
import type { StShellStyles } from '../../shell_environment/index.js';
import type { ReopenPrompt } from '../reopen_prompt/index.js';
import type { ScreenFade } from '../screen_fade/index.js';
import { _, format } from '../../translation/index.js';
import { ProfileSwitcherPopup } from './switcher_popup/index.js';

const SHORTCUT_KEY = 'quick-switch';
const VEIL_IN_MILLISECONDS = 320;
const VEIL_OUT_MILLISECONDS = 600;
const MINIMUM_VEIL_MILLISECONDS = 350;
/** GNOME Shell cross-fades a new wallpaper for about a second; it finishes behind the black veil. */
const WALLPAPER_SETTLE_MILLISECONDS = 1100;
/** The Shell and open apps redraw in their new colors shortly after the settings change. */
const DESKTOP_SETTLE_MILLISECONDS = 500;
/** Never leave the screen dark for long, even if applying hangs. */
const APPLY_TIMEOUT_MILLISECONDS = 12_000;

type Applied = WorkerReplies['apply'];

/**
 * Switching profiles never shows anything half done: the whole screen first fades to black, and only then is the
 * profile applied, so panels and apps reload unseen; once everything has settled, the screen fades back in, finished.
 * The quick switcher opens on the shortcut; Theme My GNOME's own window asks for a switch over D-Bus.
 */
export class ProfileSwitcher {
    private profiles: ProfileSummary[] | null = null;
    private loading: Promise<ProfileSummary[]> | null = null;
    private popup: InstanceType<typeof ProfileSwitcherPopup> | null = null;
    private busy = false;
    private bound = false;
    private settingsChanged = 0;
    private monitor: Gio.FileMonitor | null = null;

    constructor(
        private readonly settings: Gio.Settings,
        private readonly preferences: Preferences,
        private readonly worker: WorkerClient,
        private readonly reopenApps: ReopenApps,
        private readonly prompt: ReopenPrompt,
        private readonly fade: ScreenFade,
        private readonly shellStyles: StShellStyles,
        private readonly clock: Clock,
        private readonly fileSystem: FileSystem,
        private readonly logger: Logger,
        private readonly profilesDirectory: string,
    ) {}

    enable(): void {
        const stylesheet = this.preferences.shellStylesheet();
        if (stylesheet)
            this.shellStyles.load(stylesheet);
        this.settingsChanged = this.settings.connect('changed', (_settings, key: string) => {
            if (key === SHORTCUT_KEY || key === 'quick-switch-enabled')
                this.bindShortcut();
        });
        this.bindShortcut();
        this.fileSystem.makeDirectories(this.profilesDirectory);
        this.monitor = Gio.File.new_for_path(this.profilesDirectory).monitor_directory(Gio.FileMonitorFlags.NONE, null);
        this.monitor.connect('changed', () => {
            this.profiles = null;
        });
        void this.migrate();
    }

    /** Takes over Chameleon's profiles and settings, and Kvantum's color schemes, the first time; then reads the profiles. */
    private async migrate(): Promise<void> {
        if (!this.preferences.migratedFromChameleon() || !this.preferences.migratedKvantumSchemes()) {
            try {
                const { done, kvantum } = await this.worker.run({ command: 'migrate' });
                if (done.length > 0) {
                    this.logger.info(`Taken over from Chameleon: ${done.join(', ')}`);
                    Main.notify('Theme My GNOME', format(_('Taken over from Chameleon: %s.'), done.join(', ')));
                }
                if (kvantum.length > 0) {
                    this.logger.info(`Taken over from Kvantum: ${kvantum.join(', ')}`);
                    Main.notify('Theme My GNOME', format(_('Kvantum is no longer needed. Its colors are now Theme My GNOME schemes: %s.'), kvantum.join(', ')));
                }
            } catch (error) {
                this.logger.error("Could not take over Chameleon's profiles and settings or Kvantum's schemes", error);
            }
            this.profiles = null;
        }
        void this.summaries();
    }

    disable(): void {
        this.unbindShortcut();
        if (this.settingsChanged)
            this.settings.disconnect(this.settingsChanged);
        this.settingsChanged = 0;
        this.monitor?.cancel();
        this.monitor = null;
        this.popup?.destroy();
        this.popup = null;
        this.prompt.destroy();
        this.fade.destroy();
        this.shellStyles.clear();
    }

    /** Switches to the profile saved at this path, as the quick switcher would. */
    async switchTo(path: string): Promise<Applied | null> {
        const profile = (await this.summaries()).find(candidate => candidate.path === path);
        if (profile === undefined)
            throw new Error(`No profile is saved at ${path}.`);
        return this.apply(profile);
    }

    /**
     * Applies a look that is not a saved profile (the preferences window's draft) the same way: it does not become
     * the current profile. null when the user cancelled it.
     */
    async applyDraft(text: string): Promise<Applied | null> {
        const { profile } = await this.worker.run({ command: 'summarize', profile: text });
        return this.apply(profile, text);
    }

    private bindShortcut(): void {
        this.unbindShortcut();
        if (!this.preferences.quickSwitch().enabled)
            return;
        const action = Main.wm.addKeybinding(SHORTCUT_KEY, this.settings, Meta.KeyBindingFlags.NONE, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW,
            (_display: Meta.Display, _window: Meta.Window, _event: unknown, binding: Meta.KeyBinding) => void this.pressed(action, binding));
        this.bound = action !== Meta.KeyBindingAction.NONE;
    }

    private unbindShortcut(): void {
        if (this.bound)
            Main.wm.removeKeybinding(SHORTCUT_KEY);
        this.bound = false;
    }

    private summaries(): Promise<ProfileSummary[]> {
        if (this.profiles !== null)
            return Promise.resolve(this.profiles);
        this.loading ??= this.worker.run({ command: 'describe' }).then(reply => {
            this.profiles = reply.profiles;
            return reply.profiles;
        }).catch(error => {
            this.logger.error('Could not read the profiles', error);
            return [];
        }).finally(() => {
            this.loading = null;
        });
        return this.loading;
    }

    /** Opens the quick switcher without its shortcut (from the panel menu): it stays up until a profile is picked. */
    showSwitcher(): void {
        this.open(Meta.KeyBindingAction.NONE, '', 0).catch(error => this.logger.error('Could not open the switcher', error));
    }

    private pressed(action: number, binding: Meta.KeyBinding): Promise<void> {
        return this.open(action, binding.get_name(), binding.get_mask());
    }

    private async open(action: number, name: string, mask: number): Promise<void> {
        if (this.busy || this.popup !== null)
            return;
        const profiles = await this.summaries();
        if (profiles.length < 2) {
            Main.notify('Theme My GNOME', _('Save at least two profiles to switch between them.'));
            return;
        }
        const current = Math.max(0, profiles.findIndex(profile => profile.path === this.preferences.currentProfile()));
        const popup = new ProfileSwitcherPopup(profiles, current, action, {
            chosen: index => {
                this.popup = null;
                this.apply(profiles[index]!).catch(error => this.logger.error('Switching profiles failed', error));
            },
            cancelled: () => {
                this.popup = null;
            },
        });
        this.popup = popup;
        if (!popup.show(false, name, mask))
            popup.destroy();
    }

    /** Whether open apps need reopening to show the profile; reapplying the profile in use counts, to fix what did not take. */
    private lookChanges(profile: ProfileSummary, current: ProfileSummary | undefined): boolean {
        return current === undefined || current.path === profile.path || current.look !== profile.look;
    }

    private async apply(profile: ProfileSummary, draft: string | null = null): Promise<Applied | null> {
        if (this.busy)
            throw new Error('Another look is being applied.');
        this.busy = true;
        try {
            return await this.switchProfile(profile, draft);
        } finally {
            this.busy = false;
            this.profiles = null;
        }
    }

    private async switchProfile(profile: ProfileSummary, draft: string | null): Promise<Applied | null> {
        const current = (this.profiles ?? (await this.summaries())).find(candidate => candidate.path === this.preferences.currentProfile());
        this.logger.info(`${current?.path === profile.path ? 'Reapplying' : 'Switching to'} ${profile.name}`);
        const relaunches = this.lookChanges(profile, current) ? await this.prompt.choose() : [];
        if (relaunches === null) {
            this.logger.info('Switching cancelled');
            return null;
        }
        const text = draft ?? this.fileSystem.readText(profile.path);
        if (text === null) {
            Main.notifyError('Theme My GNOME', format(_('Could not read the profile %s.'), profile.name));
            return null;
        }
        const skipping = await this.updateLoginScreenFirst(text);
        await this.fade.down(VEIL_IN_MILLISECONDS);
        const blackAt = this.clock.now();
        const settle = Math.max(DESKTOP_SETTLE_MILLISECONDS, current?.wallpaper !== profile.wallpaper ? WALLPAPER_SETTLE_MILLISECONDS : 0);
        let appliedAt = 0;
        let applied: Applied | null = null;
        const work = this.reopenApps.around(relaunches, () => this.worker.run({ command: 'apply', profile: text, skipping })).then(reply => {
            appliedAt = this.clock.now();
            this.finish(profile, reply, draft === null);
            applied = reply;
            return reply;
        });
        work.catch(error => {
            appliedAt = this.clock.now();
            this.logger.error('Applying the profile failed', error);
        });
        await Promise.race([work.catch(() => null), this.clock.sleep(APPLY_TIMEOUT_MILLISECONDS)]);
        if (appliedAt === 0)
            this.logger.warn('Applying the profile is taking too long; showing the screen again');
        const now = this.clock.now();
        const wait = appliedAt === 0 ? 0 : Math.max(MINIMUM_VEIL_MILLISECONDS - (now - blackAt), settle - (now - appliedAt));
        if (wait > 0)
            await this.clock.sleep(wait);
        await this.fade.up(VEIL_OUT_MILLISECONDS);
        if (applied === null)
            throw new Error('Applying did not finish.');
        return applied;
    }

    /**
     * The login screen needs the administrator password: it is updated on its own before the screen goes dark, so the
     * system's password dialog is in plain sight.
     */
    private async updateLoginScreenFirst(profile: string): Promise<string[]> {
        try {
            if (!(await this.worker.run({ command: 'login-screen-needs-password', profile })).needsPassword)
                return [];
            const { result } = await this.worker.run({ command: 'update-login-screen', profile });
            if (!result.succeeded)
                this.logger.warn(`The login screen was not updated: ${result.message}`);
        } catch (error) {
            this.logger.error('Updating the login screen failed', error);
        }
        return ['login_screen'];
    }

    private finish(profile: ProfileSummary, reply: Applied, isProfile: boolean): void {
        if (isProfile)
            this.preferences.setCurrentProfile(profile.path);
        if (reply.shellStylesheet !== null) {
            if (reply.shellStylesheet)
                this.shellStyles.load(reply.shellStylesheet);
            else
                this.shellStyles.clear();
            this.preferences.setShellStylesheet(reply.shellStylesheet);
        }
        this.preferences.setShellBlur(reply.shellBlur === null ? '' : JSON.stringify(reply.shellBlur));
        for (const failure of reply.results.filter(result => !result.succeeded))
            this.logger.warn(`${failure.label} failed: ${failure.message}`);
    }
}
