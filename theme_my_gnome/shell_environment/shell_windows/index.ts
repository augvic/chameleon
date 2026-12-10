import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import type { OpenWindows, WindowLayout } from '../../actions/index.js';
import type { OpenWindow } from '../../models/index.js';
import { EXTENSION_PREFERENCES_APP, isExtensionPreferencesApp } from '../../models/open_window/index.js';

const PREFERENCES_REQUEST_MICROSECONDS = 10_000_000;
const OPENING_TRANSITIONS = ['opacity', 'scale-x', 'scale-y', 'x', 'y', 'translation-x', 'translation-y', 'width', 'height'];

/**
 * The windows GNOME Shell manages: which apps have windows open and where, closing them, and putting them back in
 * place when they open again. Windows still drawing their first frame are not listed yet, so waiting for reopened
 * apps ends only once they show (and are placed).
 */
export class ShellWindows implements OpenWindows {
    private plan: OpenWindow[] = [];
    private readonly drawing = new Set<Meta.Window>();
    private readonly replacements = new WeakMap<OpenWindow, Meta.Window>();
    private readonly preferencesUuids = new WeakMap<Meta.Window, string>();
    private pendingPreferences: { uuid: string; expires: number } | null = null;
    private windowCreated = 0;

    enable(): void {
        this.windowCreated = global.display.connect('window-created', (_display: Meta.Display, window: Meta.Window) => this.onWindowCreated(window));
    }

    disable(): void {
        if (this.windowCreated)
            global.display.disconnect(this.windowCreated);
        this.windowCreated = 0;
        this.plan = [];
        this.drawing.clear();
        this.pendingPreferences = null;
    }

    expectPreferences(uuid: string): () => void {
        if (this.appWindows().some(window => isExtensionPreferencesApp(this.appId(window))))
            return () => {};
        const request = { uuid, expires: GLib.get_monotonic_time() + PREFERENCES_REQUEST_MICROSECONDS };
        this.pendingPreferences = request;
        return () => {
            if (this.pendingPreferences === request)
                this.pendingPreferences = null;
        };
    }

    windows(): OpenWindow[] {
        return this.appWindows().filter(window => !this.drawing.has(window)).map(window => this.describe(window)).filter(window => window.app);
    }

    captureLayout(): WindowLayout {
        const focused = global.display.get_focus_window();
        const stack = global.display.sort_windows_by_stacking(this.appWindows());
        const saved = new Map(stack.filter(window => !this.drawing.has(window)).map(window => [window, this.describe(window)]));
        return {
            windows: [...saved.values()].filter(window => window.app),
            restore: () => {
                if (!this.windowCreated)
                    return;
                const live = new Set(global.display.list_all_windows());
                const current = (original: Meta.Window): Meta.Window | undefined => {
                    if (live.has(original))
                        return original;
                    const entry = saved.get(original);
                    const replacement = entry && this.replacements.get(entry);
                    return replacement && live.has(replacement) ? replacement : undefined;
                };
                const focus = focused && current(focused);
                if (focus && !focus.minimized && focus !== global.display.get_focus_window()) {
                    const time = global.display.get_current_time_roundtrip();
                    if (focus.located_on_workspace(global.workspace_manager.get_active_workspace()))
                        focus.focus(time);
                    else
                        focus.get_workspace()?.activate_with_focus(focus, time);
                }
                const desired = stack.map(current).filter(window => window !== undefined);
                const actual = global.display.sort_windows_by_stacking(desired);
                if (actual.some((window, index) => window !== desired[index]))
                    for (const window of desired)
                        window.raise();
            },
        };
    }

    close(apps: readonly string[]): void {
        const wanted = new Set(apps);
        const time = global.get_current_time();
        for (const window of this.appWindows())
            if (wanted.has(this.appId(window)))
                window.delete(time);
    }

    place(plan: readonly OpenWindow[]): ReturnType<OpenWindows['place']> {
        const apps = new Set(plan.map(entry => entry.app));
        this.plan = [...this.plan.filter(entry => !apps.has(entry.app)), ...[...plan].reverse()];
        const retried = new Set<OpenWindow>();
        return {
            placed: () => plan.map(entry => this.confirmPlacement(entry, retried)).every(Boolean),
            cancel: () => {
                const cancelled = new Set(plan);
                this.plan = this.plan.filter(entry => !cancelled.has(entry));
            },
        };
    }

    private confirmPlacement(entry: OpenWindow, retried: Set<OpenWindow>): boolean {
        const window = this.replacements.get(entry);
        const actor = window?.get_compositor_private() as Meta.WindowActor | null | undefined;
        if (!window || !actor || actor.is_destroyed() || OPENING_TRANSITIONS.some(name => actor.get_transition(name) !== null))
            return false;
        // Shell can set the opening opacity before it starts the transition, while waiting for the overview to hide.
        if (!window.minimized && window.located_on_workspace(global.workspace_manager.get_active_workspace()) && actor.opacity === 0)
            return false;
        const frame = window.get_frame_rect();
        if (frame.x === entry.x && frame.y === entry.y && frame.width === entry.width && frame.height === entry.height &&
            (entry.workspace < 0 || window.get_workspace()?.index() === entry.workspace) && window.is_maximized() === entry.maximized &&
            window.is_fullscreen() === entry.fullscreen && window.minimized === entry.minimized)
            return true;
        if (!retried.has(entry)) {
            retried.add(entry);
            this.position(window, entry);
        }
        return false;
    }

    private appWindows(): Meta.Window[] {
        return global.display.list_all_windows().filter(window => this.isAppWindow(window));
    }

    private isAppWindow(window: Meta.Window): boolean {
        const type = window.get_window_type();
        if (type === Meta.WindowType.NORMAL && !window.is_skip_taskbar())
            return true;
        if (!this.canTrack(type) || !isExtensionPreferencesApp(this.appId(window)))
            return false;
        // Extension Manager can open the preferences as a modal. A child dialog from the preferences is separate.
        const parent = window.get_transient_for();
        return parent === null || !isExtensionPreferencesApp(this.appId(parent));
    }

    private canTrack(type: Meta.WindowType): boolean {
        return type === Meta.WindowType.NORMAL || type === Meta.WindowType.DIALOG || type === Meta.WindowType.MODAL_DIALOG;
    }

    private appId(window: Meta.Window): string {
        const tracked = Shell.WindowTracker.get_default().get_window_app(window)?.get_id() ?? '';
        // A transient may be grouped with its parent app by the window tracker.
        if (isExtensionPreferencesApp(tracked) || window.get_wm_class() === EXTENSION_PREFERENCES_APP)
            return `${EXTENSION_PREFERENCES_APP}.desktop`;
        return tracked;
    }

    private describe(window: Meta.Window): OpenWindow {
        const frame = window.get_frame_rect();
        const extensionUuid = this.preferencesUuids.get(window);
        return {
            app: this.appId(window), pid: window.get_pid(), title: window.get_title() ?? '', x: frame.x, y: frame.y, width: frame.width, height: frame.height,
            workspace: window.get_workspace()?.index() ?? -1, maximized: window.is_maximized(), fullscreen: window.is_fullscreen(), minimized: window.minimized,
            ...(extensionUuid ? { extensionUuid } : {}),
        };
    }

    private onWindowCreated(window: Meta.Window): void {
        if (!this.canTrack(window.get_window_type()))
            return;
        // The app is only known, and placement only sticks, once the window has drawn its first frame.
        const actor = window.get_compositor_private() as Meta.WindowActor | null;
        if (!actor) {
            this.windowReady(window);
            return;
        }
        this.drawing.add(window);
        const unmanaged = window.connect('unmanaged', () => {
            window.disconnect(unmanaged);
            this.drawing.delete(window);
        });
        const firstFrame = actor.connect('first-frame', () => {
            actor.disconnect(firstFrame);
            this.windowReady(window);
        });
    }

    private windowReady(window: Meta.Window): void {
        this.drawing.delete(window);
        if ((this.plan.length === 0 && this.pendingPreferences === null) || !this.isAppWindow(window))
            return;
        const app = this.appId(window);
        if (this.pendingPreferences && isExtensionPreferencesApp(app)) {
            if (GLib.get_monotonic_time() < this.pendingPreferences.expires)
                this.preferencesUuids.set(window, this.pendingPreferences.uuid);
            this.pendingPreferences = null;
        }
        if (this.plan.length === 0)
            return;
        const title = window.get_title();
        const pid = window.get_pid();
        const matches = (entry: OpenWindow) => entry.app === app && (entry.pid <= 0 || pid !== entry.pid);
        // Match windows of the same app by title when possible. A single new window otherwise takes the frontmost spot.
        const matchingTitle = title ? this.plan.findIndex(entry => matches(entry) && entry.title === title) : -1;
        const index = matchingTitle >= 0 ? matchingTitle : this.plan.findIndex(matches);
        if (index < 0)
            return;
        const [entry] = this.plan.splice(index, 1) as [OpenWindow];
        this.replacements.set(entry, window);
        this.position(window, entry);
    }

    private position(window: Meta.Window, entry: OpenWindow): void {
        if (entry.workspace >= 0 && entry.workspace < global.workspace_manager.get_n_workspaces() && window.get_workspace()?.index() !== entry.workspace)
            window.change_workspace_by_index(entry.workspace, false);
        if (window.is_fullscreen())
            window.unmake_fullscreen();
        if (window.is_maximized())
            window.unmaximize();
        window.move_resize_frame(true, entry.x, entry.y, entry.width, entry.height);
        if (entry.maximized)
            window.maximize();
        if (entry.fullscreen)
            window.make_fullscreen();
        if (entry.minimized && !window.minimized)
            window.minimize();
        else if (!entry.minimized && window.minimized)
            window.unminimize();
    }
}
