import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import type { OpenWindows } from '../../actions/index.js';
import type { OpenWindow } from '../../models/index.js';

/** A plan waits this long for its windows; apps that never come back are forgotten. */
const PLAN_SECONDS = 120;

/**
 * The windows GNOME Shell manages: which apps have windows open and where, closing them, and putting them back in
 * place when they open again. Windows still drawing their first frame are not listed yet, so waiting for reopened
 * apps ends only once they show (and are placed).
 */
export class ShellWindows implements OpenWindows {
    private plan: OpenWindow[] = [];
    private planTimeout = 0;
    private readonly drawing = new Set<Meta.Window>();
    private windowCreated = 0;

    enable(): void {
        this.windowCreated = global.display.connect('window-created', (_display: Meta.Display, window: Meta.Window) => this.onWindowCreated(window));
    }

    disable(): void {
        if (this.windowCreated)
            global.display.disconnect(this.windowCreated);
        this.windowCreated = 0;
        if (this.planTimeout)
            GLib.source_remove(this.planTimeout);
        this.planTimeout = 0;
        this.plan = [];
        this.drawing.clear();
    }

    windows(): OpenWindow[] {
        return this.appWindows().filter(window => !this.drawing.has(window)).map(window => {
            const frame = window.get_frame_rect();
            return {
                app: this.appId(window), pid: window.get_pid(), x: frame.x, y: frame.y, width: frame.width, height: frame.height,
                workspace: window.get_workspace()?.index() ?? -1, maximized: window.is_maximized(), fullscreen: window.is_fullscreen(), minimized: window.minimized,
            };
        }).filter(window => window.app);
    }

    close(apps: readonly string[]): void {
        const wanted = new Set(apps);
        const time = global.get_current_time();
        for (const window of this.appWindows())
            if (wanted.has(this.appId(window)))
                window.delete(time);
    }

    place(plan: readonly OpenWindow[]): void {
        this.plan = [...plan];
        if (this.planTimeout)
            GLib.source_remove(this.planTimeout);
        this.planTimeout = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, PLAN_SECONDS, () => {
            this.plan = [];
            this.planTimeout = 0;
            return GLib.SOURCE_REMOVE;
        });
    }

    private appWindows(): Meta.Window[] {
        return global.display.list_all_windows().filter(window => window.get_window_type() === Meta.WindowType.NORMAL && !window.is_skip_taskbar());
    }

    private appId(window: Meta.Window): string {
        return Shell.WindowTracker.get_default().get_window_app(window)?.get_id() ?? '';
    }

    private onWindowCreated(window: Meta.Window): void {
        if (window.get_window_type() !== Meta.WindowType.NORMAL)
            return;
        // The app is only known, and placement only sticks, once the window has drawn its first frame.
        const actor = window.get_compositor_private() as Meta.WindowActor | null;
        if (!actor) {
            this.placeIfPlanned(window);
            return;
        }
        this.drawing.add(window);
        const unmanaged = window.connect('unmanaged', () => {
            window.disconnect(unmanaged);
            this.drawing.delete(window);
        });
        const firstFrame = actor.connect('first-frame', () => {
            actor.disconnect(firstFrame);
            this.placeIfPlanned(window);
            this.drawing.delete(window);
        });
    }

    private placeIfPlanned(window: Meta.Window): void {
        if (this.plan.length === 0)
            return;
        const index = this.plan.findIndex(entry => entry.app === this.appId(window));
        if (index < 0)
            return;
        const [entry] = this.plan.splice(index, 1) as [OpenWindow];
        if (entry.workspace >= 0 && entry.workspace < global.workspace_manager.get_n_workspaces())
            window.change_workspace_by_index(entry.workspace, false);
        if (window.is_maximized())
            window.unmaximize();
        window.move_resize_frame(true, entry.x, entry.y, entry.width, entry.height);
        if (entry.maximized)
            window.maximize();
        if (entry.fullscreen)
            window.make_fullscreen();
        if (entry.minimized)
            window.minimize();
    }
}
