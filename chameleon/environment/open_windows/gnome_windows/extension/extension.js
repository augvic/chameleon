// Chameleon's GNOME Shell extension: lets Chameleon see which apps have windows open and where, close them and
// put them back in place when they open again, so a new color scheme or icon theme reaches every app. Only GNOME Shell
// knows windows on Wayland, so this small extension answers on its D-Bus connection. It shares no titles or
// contents: only each window's app, process, position, size, workspace and state.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const OBJECT_PATH = '/io/github/chameleon/Windows';
const INTERFACE = `<node>
  <interface name="io.github.chameleon.Windows">
    <method name="List"><arg type="s" direction="out" name="windows"/></method>
    <method name="Close"><arg type="s" direction="in" name="apps"/></method>
    <method name="Place"><arg type="s" direction="in" name="plan"/></method>
  </interface>
</node>`;
// A plan waits this long for its windows; apps that never come back are forgotten.
const PLAN_SECONDS = 120;

export default class ChameleonWindows extends Extension {
    enable() {
        this._plan = [];
        this._planTimeout = 0;
        // Windows that have not drawn their first frame yet: not listed, so Chameleon waits for them to be shown
        // (and placed) before it shows the screen again.
        this._drawing = new Set();
        this._exported = Gio.DBusExportedObject.wrapJSObject(INTERFACE, this);
        this._exported.export(Gio.DBus.session, OBJECT_PATH);
        this._windowCreated = global.display.connect('window-created', (_display, window) => this._onWindowCreated(window));
    }

    disable() {
        global.display.disconnect(this._windowCreated);
        this._exported.unexport();
        this._exported = null;
        if (this._planTimeout)
            GLib.source_remove(this._planTimeout);
        this._planTimeout = 0;
        this._plan = [];
        this._drawing.clear();
    }

    _appWindows() {
        return global.display.list_all_windows().filter(window => window.get_window_type() === Meta.WindowType.NORMAL && !window.is_skip_taskbar());
    }

    _shownWindows() {
        return this._appWindows().filter(window => !this._drawing.has(window));
    }

    _appId(window) {
        const app = Shell.WindowTracker.get_default().get_window_app(window);
        return app ? app.get_id() : '';
    }

    List() {
        return JSON.stringify(this._shownWindows().map(window => {
            const frame = window.get_frame_rect();
            const workspace = window.get_workspace();
            return {
                app: this._appId(window),
                pid: window.get_pid(),
                x: frame.x, y: frame.y, width: frame.width, height: frame.height,
                workspace: workspace ? workspace.index() : -1,
                maximized: window.is_maximized(),
                fullscreen: window.is_fullscreen(),
                minimized: window.minimized,
            };
        }));
    }

    Close(apps) {
        const wanted = new Set(JSON.parse(apps));
        const time = global.get_current_time();
        for (const window of this._appWindows()) {
            if (wanted.has(this._appId(window)))
                window.delete(time);
        }
    }

    Place(plan) {
        this._plan = JSON.parse(plan);
        if (this._planTimeout)
            GLib.source_remove(this._planTimeout);
        this._planTimeout = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, PLAN_SECONDS, () => {
            this._plan = [];
            this._planTimeout = 0;
            return GLib.SOURCE_REMOVE;
        });
    }

    _onWindowCreated(window) {
        if (window.get_window_type() !== Meta.WindowType.NORMAL)
            return;
        // The app is only known, and placement only sticks, once the window has drawn its first frame.
        const actor = window.get_compositor_private();
        if (!actor) {
            this._placeIfPlanned(window);
            return;
        }
        this._drawing.add(window);
        const unmanaged = window.connect('unmanaged', () => {
            window.disconnect(unmanaged);
            this._drawing.delete(window);
        });
        const handler = actor.connect('first-frame', () => {
            actor.disconnect(handler);
            this._placeIfPlanned(window);
            this._drawing.delete(window);
        });
    }

    _placeIfPlanned(window) {
        if (this._plan.length === 0)
            return;
        const index = this._plan.findIndex(entry => entry.app === this._appId(window));
        if (index < 0)
            return;
        const [entry] = this._plan.splice(index, 1);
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
