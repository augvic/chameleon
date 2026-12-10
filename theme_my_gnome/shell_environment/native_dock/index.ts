import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const ENABLED = 'native-dock-enabled';
const ICON_SIZE = 44;

/** A small persistent dock built from GNOME's installed apps, favorites and live window state. */
export class NativeDock {
    private readonly dock: St.BoxLayout;
    private readonly shellSettings = new Gio.Settings({ schema_id: 'org.gnome.shell' });
    private readonly appSystem = Shell.AppSystem.get_default();
    private readonly connections: [GObject.Object, number][] = [];
    private enabled = false;

    constructor(private readonly settings: Gio.Settings) {
        this.dock = new St.BoxLayout({
            name: 'theme-my-gnome-native-dock',
            vertical: true,
            style_class: 'theme-my-gnome-native-dock',
            y_align: Clutter.ActorAlign.CENTER,
            visible: false,
        });
        Main.layoutManager.addChrome(this.dock, { affectsStruts: true, trackFullscreen: true });
        this.connect(settings, `changed::${ENABLED}`, () => this.updateEnabled());
        this.connect(this.shellSettings, 'changed::favorite-apps', () => this.refresh());
        this.connect(this.appSystem, 'installed-changed', () => this.refresh());
        this.connect(this.appSystem as unknown as GObject.Object, 'app-state-changed', () => this.refresh());
        this.connect(global.display, 'window-created', (_display, window) => {
            this.connect(window, 'unmanaged', () => this.refresh());
            this.refresh();
        });
        this.connect(Main.layoutManager, 'monitors-changed', () => this.position());
        this.connect(Main.overview as unknown as GObject.Object, 'showing', () => this.updateVisibility());
        this.connect(Main.overview as unknown as GObject.Object, 'hiding', () => this.updateVisibility());
        this.updateEnabled();
    }

    disable(): void {
        this.connections.forEach(([object, id]) => object.disconnect(id));
        this.connections.length = 0;
        Main.layoutManager.removeChrome(this.dock);
        this.dock.destroy();
    }

    connect(object: GObject.Object, signal: string, callback: (...args: any[]) => void): void {
        const id = (object as unknown as { connect(signal: string, callback: (...args: any[]) => void): number }).connect(signal, callback);
        this.connections.push([object, id]);
    }

    updateEnabled(): void {
        this.enabled = this.settings.get_boolean(ENABLED);
        if (this.enabled)
            this.refresh();
        this.updateVisibility();
    }

    updateVisibility(): void {
        this.dock.visible = this.enabled && !Main.overview.visible;
    }

    position(): void {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        this.dock.set_position(monitor.x, monitor.y);
        this.dock.set_height(monitor.height);
    }

    refresh(): void {
        if (!this.enabled)
            return;
        for (const child of this.dock.get_children())
            child.destroy();
        const apps = new Map<string, Shell.App>();
        for (const id of this.shellSettings.get_strv('favorite-apps')) {
            const app = this.appSystem.lookup_app(id);
            if (app)
                apps.set(id, app);
        }
        for (const app of this.appSystem.get_running()) {
            const id = app.get_id();
            if (id)
                apps.set(id, app);
        }
        for (const app of apps.values())
            this.addApp(app);
        const launcher = new St.Button({
            style_class: 'theme-my-gnome-dock-button',
            can_focus: true,
            track_hover: true,
            child: new St.Icon({ icon_name: 'view-app-grid-symbolic', icon_size: ICON_SIZE }),
            accessible_name: 'Show Applications',
        });
        launcher.connect('clicked', () => this.showApplications());
        this.dock.add_child(launcher);
        this.position();
    }

    showApplications(): void {
        const overview = Main.overview as unknown as {
            showApps?: () => void;
            dash?: { showAppsButton?: { checked: boolean } };
            toggle: () => void;
        };
        if (overview.showApps)
            overview.showApps();
        else if (overview.dash?.showAppsButton)
            overview.dash.showAppsButton.checked = true;
        else
            overview.toggle();
    }

    addApp(app: Shell.App): void {
        const icon = app.get_icon();
        if (!icon)
            return;
        const button = new St.Button({
            style_class: 'theme-my-gnome-dock-button',
            can_focus: true,
            track_hover: true,
            child: new St.Icon({ gicon: icon, icon_size: ICON_SIZE }),
            accessible_name: app.get_name(),
        });
        const running = app.get_state() === Shell.AppState.RUNNING;
        if (running)
            button.add_style_class_name('running');
        button.connect('clicked', () => app.activate());
        button.connect('scroll-event', (_button, event) => {
            const windows = app.get_windows();
            if (windows.length > 1) {
                const direction = event.get_scroll_direction();
                const next = direction === Clutter.ScrollDirection.DOWN ? windows[windows.length - 1] : windows[0];
                if (next)
                    Main.activateWindow(next);
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        this.dock.add_child(button);
    }
}
