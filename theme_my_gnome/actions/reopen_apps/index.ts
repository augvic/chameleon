import type { DesktopEntries } from '../../catalog/index.js';
import type { AppProcesses, Clock, FileSystem } from '../../environment/index.js';
import type { AppProcess, AppRelaunch, DesktopEntry, OpenWindow } from '../../models/index.js';

/**
 * Apps that only show a new look when they start again: libadwaita and GTK 4 apps read the scheme once, and Qt apps
 * keep parts of the old palette and icons. GTK 3 apps restyle live through the generated theme, and Electron apps
 * draw their own colors, so they are left open.
 */
const RESTART_LIBRARIES = ['libadwaita-1', 'libgtk-4.so', 'libQt6Widgets', 'libQt5Widgets'];
const SKIPPED_CATEGORIES = new Set(['TerminalEmulator']);
/**
 * Apps never ended: GNOME's window for extension preferences, where Theme My GNOME's own window lives, would close
 * under the user while it applies.
 */
const KEPT_APPS = new Set(['org.gnome.Shell.Extensions', 'org.gnome.Shell.Extensions.desktop']);
/** Words in a command line that start an app with no window, to wait in the background (GNOME Software, EasyEffects). */
const BACKGROUND_OPTIONS = new Set(['--gapplication-service', '--service-mode', '--hide-window', '--background', '--hidden', '--minimized', '--tray', '--daemon']);
/** Programs that run other programs: a process of one says nothing of which app it is. */
const INTERPRETER = /^(python[0-9.]*|perl[0-9.]*|ruby[0-9.]*|node|nodejs|java|gjs(-console)?|sh|bash|dash|zsh|env|bwrap|flatpak.*|electron[0-9]*|qemu.*|wine.*|mono)$/;
/** Apps whose process is not gone even after a kill (one stuck in the kernel) are reopened once they are, for this long. */
const LATE_EXIT_MILLISECONDS = 60_000;
const LATE_POLL_MILLISECONDS = 200;
/**
 * Reopening waits for the apps' windows to be back before the change counts as done, so the screen is shown again only
 * once they are: for this long at most, so an app that never opens a window cannot hold the dark screen.
 */
const WINDOWS_WAIT_MILLISECONDS = 8000;
/**
 * Once every app shows a window, apps that had several get this much longer to bring the others back: some restore all
 * their windows (Files), others open just one.
 */
const EXTRA_WINDOWS_MILLISECONDS = 1000;
const WINDOWS_POLL_MILLISECONDS = 100;

/** The windows GNOME Shell manages. */
export interface OpenWindows {
    windows(): OpenWindow[];
    /** Closes the apps' windows, as their close buttons would. */
    close(apps: readonly string[]): void;
    /** Puts each window that opens next for one of these apps where the matching one was. */
    place(plan: readonly OpenWindow[]): void;
}

/** Starts apps the way the desktop does, so each gets its own systemd scope. */
export interface AppLauncher {
    open(entry: { desktopFile: string; command: readonly string[] }): void;
    startInBackground(command: readonly string[]): void;
}

/**
 * Ends the apps that only show a new color scheme or icon theme once they start again, and starts them again: apps
 * with windows open where their windows were, and apps running in the background (GNOME Software, apps in the tray)
 * the way they were started, so none keeps the old look until the next login.
 *
 * Apps are killed rather than asked to close: asking takes seconds for some apps (saving a session, ending helpers)
 * and brings them back after the screen is shown again, so the user is told up front that unsaved work is lost.
 * Terminals are never ended, as that would end what runs in them.
 */
export class ReopenApps {
    constructor(
        private readonly openWindows: OpenWindows,
        private readonly desktopEntries: DesktopEntries,
        private readonly appProcesses: AppProcesses,
        private readonly launcher: AppLauncher,
        private readonly clock: Clock,
        private readonly fileSystem: FileSystem,
        private readonly autostart: readonly string[],
    ) {}

    /** Apps with windows first, then apps running in the background. */
    candidates(): AppRelaunch[] {
        const windows = this.openWindows.windows();
        const grouped = new Map<string, OpenWindow[]>();
        for (const window of windows)
            grouped.set(window.app, [...(grouped.get(window.app) ?? []), window]);
        const relaunches: AppRelaunch[] = [];
        const shown = new Set<string>();
        const kept = new Set(this.appProcesses.running().filter(process => KEPT_APPS.has(process.app)).map(process => process.pid));
        for (const [app, appWindows] of grouped) {
            const entry = this.desktopEntries.find(app);
            if (entry !== null)
                shown.add(entry.identifier);
            if (KEPT_APPS.has(app) || appWindows.some(window => kept.has(window.pid)))
                continue;
            if (entry === null || !this.canRestart(entry) || !appWindows.some(window => this.needsRestart(window.pid)))
                continue;
            const pids = [...new Set(appWindows.map(window => window.pid).filter(pid => pid > 0))].sort((a, b) => a - b);
            relaunches.push({ app, name: entry.name, desktopFile: entry.path, command: entry.command, windows: appWindows, pids, background: false });
        }
        return [...relaunches, ...this.background(shown, new Set(windows.map(window => window.pid)))];
    }

    /**
     * Apps whose processes show no window. Only an app that was started in the background (at login, or as a service)
     * is started that way again; others are opened anew the next time the user opens them.
     */
    background(shown: ReadonlySet<string>, windowPids: ReadonlySet<number>): AppRelaunch[] {
        const grouped = new Map<string, AppProcess[]>();
        for (const process of this.appProcesses.running())
            grouped.set(process.app, [...(grouped.get(process.app) ?? []), process]);
        const relaunches: AppRelaunch[] = [];
        for (const [app, processes] of grouped) {
            if (KEPT_APPS.has(app) || processes.some(process => windowPids.has(process.pid)))
                continue;
            const restarting = processes.filter(process => this.needsRestart(process.pid));
            if (restarting.length === 0)
                continue;
            const main = restarting[0]!;
            const entry = main.service ? this.backgroundEntry(app) ?? this.desktopEntries.findByProgram(main.command[0] ?? '') : this.backgroundEntry(app);
            if (entry === null || shown.has(entry.identifier) || !this.canRestart(entry))
                continue;
            // A service of its own is started again by systemd, as at login.
            const command = !main.dbusActivated && !main.service && this.startedInBackground(entry, main) ? main.command : [];
            relaunches.push({
                app, name: entry.name, desktopFile: entry.path, command, windows: [], pids: restarting.map(process => process.pid), background: true,
                ...(main.service ? { service: main.service } : {}),
            });
        }
        return relaunches;
    }

    /**
     * A unit names the app after the launcher that started it, when there is one (app-gnome-org.gnome.Software,
     * app-flatpak-org.keepassxc.KeePassXC): a first word with no dot is tried as a launcher first.
     */
    backgroundEntry(app: string): DesktopEntry | null {
        const dash = app.indexOf('-');
        const launcher = dash < 0 ? app : app.slice(0, dash);
        const rest = dash < 0 ? '' : app.slice(dash + 1);
        const names = rest && !launcher.includes('.') ? [rest, app] : [app];
        for (const name of names) {
            const entry = this.desktopEntries.find(name);
            if (entry !== null)
                return entry;
        }
        return null;
    }

    canRestart(entry: DesktopEntry): boolean {
        return !entry.terminal && !entry.categories.some(category => SKIPPED_CATEGORIES.has(category));
    }

    startedInBackground(entry: DesktopEntry, process: AppProcess): boolean {
        return process.command.some(word => BACKGROUND_OPTIONS.has(word)) || this.autostart.some(folder => this.fileSystem.isFile(`${folder}/${entry.identifier}`));
    }

    /** Runs the operation with those apps ended, and starts them again after it. */
    async around<Result>(relaunches: readonly AppRelaunch[], operation: () => Promise<Result>): Promise<Result> {
        if (relaunches.length === 0)
            return operation();
        const ended = new Set(relaunches.flatMap(relaunch => relaunch.pids));
        const executables = new Set([...ended].map(pid => this.appProcesses.executable(pid)).filter(executable => executable && !this.isInterpreter(executable)));
        await this.close(relaunches);
        try {
            return await operation();
        } finally {
            // Something may have started one of these apps again meanwhile (the Shell's search asks Software and Files
            // over D-Bus): it holds the old look, and opening the app would only show its window.
            const restarted = this.appProcesses.runningExecutables(executables).filter(pid => !ended.has(pid));
            await this.appProcesses.end(restarted);
            await this.reopen(relaunches);
        }
    }

    async close(relaunches: readonly AppRelaunch[]): Promise<void> {
        const unknown = relaunches.filter(relaunch => relaunch.pids.length === 0 && relaunch.windows.length > 0).map(relaunch => relaunch.app);
        if (unknown.length > 0)
            // A window whose process the desktop does not know can only be closed, as its close button would.
            this.openWindows.close(unknown);
        await this.appProcesses.end(relaunches.flatMap(relaunch => relaunch.pids));
    }

    /** Programs that run many unrelated things (scripts, sandboxes): a new process of one is not the same app. */
    isInterpreter(executable: string): boolean {
        return INTERPRETER.test(executable.slice(executable.lastIndexOf('/') + 1));
    }

    async reopen(relaunches: readonly AppRelaunch[]): Promise<void> {
        const ended = relaunches.filter(relaunch => !this.isRunning(relaunch));
        this.start(ended);
        const late = relaunches.filter(relaunch => !ended.includes(relaunch));
        if (late.length > 0)
            void this.reopenWhenEnded(late);
        await this.waitForWindows(ended);
    }

    /** Returns once the reopened apps show their windows again (see WINDOWS_WAIT_MILLISECONDS). */
    async waitForWindows(relaunches: readonly AppRelaunch[]): Promise<void> {
        const expected = new Map<string, number>();
        for (const relaunch of relaunches)
            if (relaunch.windows.length > 0 && !relaunch.background)
                expected.set(relaunch.app, (expected.get(relaunch.app) ?? 0) + relaunch.windows.length);
        if (expected.size === 0)
            return;
        const deadline = this.clock.now() + WINDOWS_WAIT_MILLISECONDS;
        let allShownAt = 0;
        while (this.clock.now() < deadline) {
            const shown = new Map<string, number>();
            for (const window of this.openWindows.windows())
                shown.set(window.app, (shown.get(window.app) ?? 0) + 1);
            if ([...expected].every(([app, count]) => (shown.get(app) ?? 0) >= count))
                return;
            if ([...expected.keys()].every(app => (shown.get(app) ?? 0) > 0)) {
                allShownAt ||= this.clock.now();
                if (this.clock.now() - allShownAt >= EXTRA_WINDOWS_MILLISECONDS)
                    return;
            }
            await this.clock.sleep(WINDOWS_POLL_MILLISECONDS);
        }
    }

    start(relaunches: readonly AppRelaunch[]): void {
        const shown = relaunches.filter(relaunch => !relaunch.background);
        if (shown.length > 0)
            this.openWindows.place(shown.flatMap(relaunch => relaunch.windows));
        for (const relaunch of shown)
            this.launcher.open(relaunch);
        for (const relaunch of relaunches)
            if (relaunch.background && relaunch.service)
                this.appProcesses.startService(relaunch.service);
            else if (relaunch.background && relaunch.command.length > 0)
                this.launcher.startInBackground(relaunch.command);
    }

    async reopenWhenEnded(relaunches: readonly AppRelaunch[]): Promise<void> {
        const deadline = this.clock.now() + LATE_EXIT_MILLISECONDS;
        let waiting = [...relaunches];
        while (waiting.length > 0 && this.clock.now() < deadline) {
            const ended = waiting.filter(relaunch => !this.isRunning(relaunch));
            this.start(ended);
            waiting = waiting.filter(relaunch => !ended.includes(relaunch));
            if (waiting.length > 0)
                await this.clock.sleep(LATE_POLL_MILLISECONDS);
        }
    }

    isRunning(relaunch: AppRelaunch): boolean {
        return relaunch.pids.some(pid => this.appProcesses.isRunning(pid));
    }

    needsRestart(pid: number): boolean {
        const maps = pid > 0 ? this.appProcesses.libraries(pid) : '';
        return RESTART_LIBRARIES.some(library => maps.includes(library));
    }
}
