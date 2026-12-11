import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const ENABLED = 'native-dock-enabled';
const POSITION = 'native-dock-position';
const AUTO_HIDE = 'native-dock-auto-hide';
const ICON_SIZE = 'native-dock-icon-size';

/** A small persistent dock built from GNOME's installed apps, favorites and live window state. */
export class NativeDock {
    private readonly dock: St.BoxLayout;
    private readonly revealBar: St.Widget;
    private readonly shellSettings = new Gio.Settings({ schema_id: 'org.gnome.shell' });
    private readonly appSystem = Shell.AppSystem.get_default();
    private readonly connections: [GObject.Object, number][] = [];
    private enabled = false;
    private autoHide = false;
    private positionName: 'left' | 'right' | 'bottom' = 'left';
    private iconSize = 48;
    private revealed = false;
    private hideSource = 0;

    constructor(private readonly settings: Gio.Settings) {
        this.dock = new St.BoxLayout({
            name: 'theme-my-gnome-native-dock',
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'theme-my-gnome-native-dock',
            visible: false,
        });
        this.revealBar = new St.Widget({ name: 'theme-my-gnome-dock-edge', reactive: true, track_hover: true, visible: false });
        Main.layoutManager.addChrome(this.dock, { affectsStruts: false, trackFullscreen: true });
        Main.layoutManager.addChrome(this.revealBar, { trackFullscreen: true });
        this.connect(settings, `changed::${ENABLED}`, () => this.updateEnabled());
        this.connect(settings, `changed::${POSITION}`, () => this.updateSettings());
        this.connect(settings, `changed::${AUTO_HIDE}`, () => this.updateSettings());
        this.connect(settings, `changed::${ICON_SIZE}`, () => this.updateSettings());
        this.connect(this.shellSettings, 'changed::favorite-apps', () => this.refresh());
        this.connect(this.appSystem, 'installed-changed', () => this.refresh());
        this.connect(this.appSystem as unknown as GObject.Object, 'app-state-changed', () => this.refresh());
        this.connect(this.dock, 'enter-event', () => this.cancelHide());
        this.connect(this.dock, 'leave-event', () => this.scheduleHide());
        this.connect(this.revealBar, 'enter-event', () => this.reveal());
        this.connect(global.display, 'window-created', (_display, window) => {
            this.connectOnce(window, 'unmanaged', () => this.refresh());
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
        this.cancelHide();
        Main.layoutManager.removeChrome(this.dock);
        Main.layoutManager.removeChrome(this.revealBar);
        this.dock.destroy();
        this.revealBar.destroy();
    }

    connect(object: GObject.Object, signal: string, callback: (...args: any[]) => void): void {
        const id = (object as unknown as { connect(signal: string, callback: (...args: any[]) => void): number }).connect(signal, callback);
        this.connections.push([object, id]);
    }

    connectOnce(object: GObject.Object, signal: string, callback: (...args: any[]) => void): void {
        const id = (object as unknown as { connect(signal: string, callback: (...args: any[]) => void): number }).connect(signal, (...args: any[]) => {
            object.disconnect(id);
            const index = this.connections.findIndex(([target, signalId]) => target === object && signalId === id);
            if (index >= 0)
                this.connections.splice(index, 1);
            callback(...args);
        });
        this.connections.push([object, id]);
    }

    updateEnabled(): void {
        this.enabled = this.settings.get_boolean(ENABLED);
        this.updateSettings();
        if (this.enabled)
            this.refresh();
        this.updateVisibility();
    }

    updateSettings(): void {
        this.positionName = this.settings.get_string(POSITION) as typeof this.positionName;
        if (!['left', 'right', 'bottom'].includes(this.positionName))
            this.positionName = 'left';
        this.autoHide = this.settings.get_boolean(AUTO_HIDE);
        this.iconSize = Math.max(24, Math.min(64, this.settings.get_int(ICON_SIZE)));
        this.revealed = false;
        Main.layoutManager.removeChrome(this.dock);
        Main.layoutManager.addChrome(this.dock, { affectsStruts: false, trackFullscreen: true });
        this.position();
        this.updateVisibility();
    }

    updateVisibility(): void {
        const desktop = this.enabled && !Main.overview.visible;
        this.dock.visible = desktop && (!this.autoHide || this.revealed);
        this.revealBar.visible = desktop && this.autoHide;
    }

    position(): void {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        const horizontal = this.positionName === 'bottom';
        this.dock.orientation = horizontal ? Clutter.Orientation.HORIZONTAL : Clutter.Orientation.VERTICAL;
        for (const side of ['left', 'right', 'bottom'])
            this.dock.remove_style_class_name(`position-${side}`);
        this.dock.add_style_class_name(`position-${this.positionName}`);
        if (horizontal) {
            const [, naturalWidth] = this.dock.get_preferred_width(-1);
            const dockWidth = Math.min(naturalWidth, Math.max(this.iconSize + 16, monitor.width - 32));
            const [, naturalHeight] = this.dock.get_preferred_height(dockWidth);
            const dockHeight = Math.min(naturalHeight, Math.max(this.iconSize + 16, monitor.height - 32));
            this.dock.set_width(dockWidth);
            this.dock.set_height(dockHeight);
            this.dock.set_position(monitor.x + Math.round((monitor.width - dockWidth) / 2), monitor.y + monitor.height - dockHeight - 16);
            this.revealBar.set_position(monitor.x, monitor.y + monitor.height - 2);
            this.revealBar.set_size(monitor.width, 2);
        } else {
            const dockWidth = this.iconSize + 16;
            const [, naturalHeight] = this.dock.get_preferred_height(dockWidth);
            const dockHeight = Math.min(naturalHeight, Math.max(this.iconSize + 16, monitor.height - 32));
            const x = this.positionName === 'right' ? monitor.x + monitor.width - dockWidth - 16 : monitor.x + 16;
            this.dock.set_size(dockWidth, dockHeight);
            this.dock.set_position(x, monitor.y + Math.round((monitor.height - dockHeight) / 2));
            this.revealBar.set_position(this.positionName === 'right' ? monitor.x + monitor.width - 2 : monitor.x, monitor.y);
            this.revealBar.set_size(2, monitor.height);
        }
        this.updateVisibility();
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
            child: new St.Icon({ icon_name: 'view-app-grid-symbolic', icon_size: this.iconSize }),
            accessible_name: 'Show Applications',
        });
        launcher.set_size(this.iconSize + 8, this.iconSize + 8);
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
            child: new St.Icon({ gicon: icon, icon_size: this.iconSize }),
            accessible_name: app.get_name(),
        });
        button.set_size(this.iconSize + 8, this.iconSize + 8);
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

    reveal(): void {
        this.cancelHide();
        this.revealed = true;
        this.updateVisibility();
    }

    scheduleHide(): void {
        if (!this.autoHide)
            return;
        this.cancelHide();
        this.hideSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 350, () => {
            this.hideSource = 0;
            this.revealed = false;
            this.updateVisibility();
            return GLib.SOURCE_REMOVE;
        });
    }

    cancelHide(): void {
        if (this.hideSource === 0)
            return;
        GLib.source_remove(this.hideSource);
        this.hideSource = 0;
    }
}
