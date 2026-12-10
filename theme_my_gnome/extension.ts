import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';

import { ReopenApps } from './actions/index.js';
import { DesktopEntries } from './catalog/index.js';
import { Configuration } from './configuration/index.js';
import { AppProcesses, FileSystem, IniEditor, MainLoopClock, PortalWarmup, SessionBus, SystemProcessControl, WorkerClient } from './environment/index.js';
import { Logger } from './logger/index.js';
import { Preferences } from './preferences/index.js';
import { ColorMath, ShellBlurStyle } from './palette/index.js';
import { ShellBlur, ShellLauncher, ShellWindows, StShellStyles } from './shell_environment/index.js';
import { DBusService, PanelIndicator, ProfileSwitcher, ReopenPrompt, ScreenFade } from './ui/index.js';

/** Everything `enable()` builds, kept so `disable()` can take it apart in reverse. */
interface Runtime {
    readonly logger: Logger;
    readonly clock: MainLoopClock;
    readonly windows: ShellWindows;
    readonly switcher: ProfileSwitcher;
    readonly service: DBusService;
    readonly blur: ShellBlur;
    readonly indicator: PanelIndicator;
}

/**
 * Composition root of the shell runtime: the one place where every component is constructed and wired, in dependency
 * order. The heavy work runs in the worker, a separate process, so the Shell never stalls.
 */
export default class ThemeMyGnomeExtension extends Extension {
    private runtime: Runtime | null = null;

    override enable(): void {
        const logger = new Logger('theme-my-gnome');
        const settings = this.getSettings();
        const configuration = new Configuration(Object.fromEntries(GLib.listenv().map(key => [key, GLib.getenv(key) ?? ''])));
        const files = new FileSystem();
        const preferences = new Preferences(settings);
        const clock = new MainLoopClock();
        const windows = new ShellWindows();
        const credentials = new Gio.Credentials();
        const processes = new AppProcesses(files, new SystemProcessControl(), clock, credentials.get_unix_user(), credentials.get_unix_pid());
        const reopenApps = new ReopenApps(windows, new DesktopEntries(configuration, new IniEditor(files), files), processes, new ShellLauncher(), clock, files,
            [`${configuration.configHome}/autostart`, `${configuration.systemRoot.replace(/\/$/, '')}/etc/xdg/autostart`]);
        const worker = new WorkerClient(`${this.path}/worker.js`, logger);
        const switcher = new ProfileSwitcher(
            settings, preferences, worker, reopenApps, new ReopenPrompt(reopenApps, preferences),
            new ScreenFade(), new StShellStyles(), clock, files, logger, configuration.profilesDirectory);
        const service = new DBusService(switcher, logger);
        const indicator = new PanelIndicator(switcher, this.path, () => this.openPreferences());
        const blur = new ShellBlur(settings, preferences, new ShellBlurStyle(new ColorMath()), configuration, files, logger);
        windows.enable();
        switcher.enable();
        service.enable();
        blur.enable();
        indicator.enable();
        new PortalWarmup(configuration, new IniEditor(files), new SessionBus()).warm();
        // Qt may have been updated since the last login: its library is built again for it, in the worker.
        worker.run({ command: 'build-qt-theme' })
            .then(({ built }) => built && logger.info('rebuilt the Qt library for the installed Qt'))
            .catch(error => logger.error('The Qt library could not be built', error));
        this.runtime = { logger, clock, windows, switcher, service, blur, indicator };
        logger.info('enabled');
    }

    override disable(): void {
        const runtime = this.runtime;
        if (runtime === null)
            return;
        runtime.indicator.disable();
        runtime.blur.disable();
        runtime.service.disable();
        runtime.switcher.disable();
        runtime.windows.disable();
        runtime.clock.cancelAll();
        runtime.logger.info('disabled');
        this.runtime = null;
    }
}
