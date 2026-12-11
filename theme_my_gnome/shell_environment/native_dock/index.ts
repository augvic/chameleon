import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const ENABLED = 'native-dock-enabled';
const POSITION = 'native-dock-position';
const AUTO_HIDE = 'native-dock-auto-hide';
const ICON_SIZE = 'native-dock-icon-size';
const DOCK_PADDING = 6;
const DOCK_SPACING = 4;
const BUTTON_PADDING = 2;
const INDICATOR_SIZE = 4;

interface DockRect {
    x: number;
    y: number;
    width: number;
    height: number;
}

/** A small persistent dock built from GNOME's installed apps, favorites and live window state. */
export class NativeDock {
    private readonly dock: St.BoxLayout;
    private readonly revealBar: St.Widget;
    private readonly shellSettings = new Gio.Settings({ schema_id: 'org.gnome.shell' });
    private readonly appSystem = Shell.AppSystem.get_default();
    private readonly connections: [GObject.Object, number][] = [];
    private readonly trackedWindows = new Set<Meta.Window>();
    private enabled = false;
    private autoHide = false;
    private positionName: 'left' | 'right' | 'bottom' = 'left';
    private iconSize = 48;
    private revealed = false;
    private hideSource = 0;
    private pointerSource = 0;
    private overviewUpdateSource = 0;
    private visibilityTarget: boolean | null = null;
    private dockOnTopChrome = false;
    private overviewDashWasVisible: boolean | null = null;
    private dockRect: DockRect = { x: 0, y: 0, width: 0, height: 0 };

    constructor(private readonly settings: Gio.Settings) {
        this.dock = new St.BoxLayout({
            name: 'theme-my-gnome-native-dock',
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'theme-my-gnome-native-dock',
            reactive: true,
            track_hover: true,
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
        this.connect(this.dock, 'enter-event', () => {
            this.cancelHide();
            this.reveal();
        });
        this.connect(this.dock, 'leave-event', () => this.scheduleHide());
        this.connect(this.dock, 'notify::hover', () => {
            if (this.dock.hover)
                this.cancelHide();
            else
                this.scheduleHide();
        });
        this.connect(this.revealBar, 'enter-event', () => this.reveal());
        this.connect(Main.overview.dash as unknown as GObject.Object, 'notify::visible', () => {
            if (this.enabled && Main.overview.visible && Main.overview.dash.visible)
                Main.overview.dash.visible = false;
        });
        this.connect(global.display, 'window-created', (_display, window) => {
            this.trackWindow(window as Meta.Window);
            this.refresh();
            this.updateVisibility();
        });
        this.connect(global.display, 'restacked', () => this.updateVisibility());
        this.connect(global.workspace_manager, 'active-workspace-changed', () => this.updateVisibility());
        this.connect(Main.layoutManager, 'monitors-changed', () => this.position());
        this.connect(Main.overview as unknown as GObject.Object, 'showing', () => {
            this.revealed = false;
            this.cancelHide();
            this.cancelPointerMonitor();
            this.cancelOverviewUpdate();
            this.attachDock(true);
            this.keepOverviewDashHidden();
            this.updateVisibility();
        });
        this.connect(Main.overview as unknown as GObject.Object, 'hiding', () => {
            this.updateVisibility();
            // `hiding` fires before overview.visible becomes false; retry after the transition so the dock can return.
            this.scheduleOverviewUpdate();
        });
        for (const window of global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null))
            this.trackWindow(window);
        this.updateEnabled();
    }

    disable(): void {
        this.connections.forEach(([object, id]) => object.disconnect(id));
        this.connections.length = 0;
        this.trackedWindows.clear();
        this.cancelHide();
        this.cancelPointerMonitor();
        this.cancelOverviewUpdate();
        this.dock.remove_all_transitions();
        this.restoreOverviewDash();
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
        this.syncOverviewDash();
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
        this.cancelHide();
        this.cancelPointerMonitor();
        this.attachDock(Main.overview.visible);
        this.position();
        this.updateVisibility();
    }

    updateVisibility(): void {
        const inOverview = Main.overview.visible;
        this.attachDock(inOverview);
        if (inOverview)
            this.keepOverviewDashHidden();
        const hasWindowInDockArea = !inOverview && !this.autoHide && this.isDockAreaOccupied();
        const shouldShowDock = this.enabled && (inOverview || (this.autoHide ? this.revealed : !hasWindowInDockArea));
        this.revealBar.visible = this.enabled && this.autoHide && !inOverview;

        if (this.visibilityTarget === shouldShowDock)
            return;
        this.visibilityTarget = shouldShowDock;
        const hidden = this.hiddenPosition();
        if (shouldShowDock) {
            if (!this.dock.visible) {
                this.dock.translation_x = hidden.x;
                this.dock.translation_y = hidden.y;
                this.dock.opacity = 0;
                this.dock.visible = true;
            }
            this.dock.ease({
                translationX: 0,
                translationY: 0,
                opacity: 255,
                duration: 180,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
            if (this.autoHide && !inOverview)
                this.startPointerMonitor();
            return;
        }

        this.cancelPointerMonitor();
        if (!this.dock.visible) {
            this.dock.translation_x = hidden.x;
            this.dock.translation_y = hidden.y;
            this.dock.opacity = 0;
            return;
        }

        this.dock.ease({
            translationX: hidden.x,
            translationY: hidden.y,
            opacity: 0,
            duration: 180,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            onStopped: finished => {
                if (finished && !this.shouldShowDock())
                    this.dock.visible = false;
            },
        });
    }

    shouldShowDock(): boolean {
        return this.enabled && (Main.overview.visible || (this.autoHide ? this.revealed : !this.isDockAreaOccupied()));
    }

    hiddenPosition(): { x: number; y: number } {
        const distance = (this.positionName === 'bottom' ? this.dockRect.height : this.dockRect.width) + 12;
        return this.positionName === 'bottom'
            ? { x: 0, y: distance }
            : { x: this.positionName === 'right' ? distance : -distance, y: 0 };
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

        const children = this.dock.get_children();
        const mainSizes = children.map(child => horizontal ? child.get_preferred_width(-1)[1] : child.get_preferred_height(-1)[1]);
        const crossSizes = children.map(child => horizontal ? child.get_preferred_height(-1)[1] : child.get_preferred_width(-1)[1]);
        const contentLength = mainSizes.reduce((sum, size) => sum + size, 0) + Math.max(0, children.length - 1) * DOCK_SPACING;
        const crossLength = Math.max(this.iconSize + BUTTON_PADDING * 2, ...crossSizes);
        const dockWidth = horizontal ? Math.min(contentLength + DOCK_PADDING * 2, monitor.width - 32) : crossLength + DOCK_PADDING * 2;
        const dockHeight = horizontal ? crossLength + DOCK_PADDING * 2 : Math.min(contentLength + DOCK_PADDING * 2, monitor.height - 32);
        const x = horizontal
            ? monitor.x + Math.round((monitor.width - dockWidth) / 2)
            : this.positionName === 'right' ? monitor.x + monitor.width - dockWidth - 16 : monitor.x + 16;
        const y = horizontal
            ? monitor.y + monitor.height - dockHeight - 16
            : monitor.y + Math.round((monitor.height - dockHeight) / 2);
        this.dock.set_size(dockWidth, dockHeight);
        this.dock.set_position(x, y);
        this.dockRect = { x, y, width: dockWidth, height: dockHeight };

        if (horizontal) {
            this.revealBar.set_position(monitor.x, monitor.y + monitor.height - 2);
            this.revealBar.set_size(monitor.width, 2);
        } else {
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

        const favoriteIds = this.shellSettings.get_strv('favorite-apps');
        const favoriteSet = new Set(favoriteIds);
        const favorites = favoriteIds.map(id => this.appSystem.lookup_app(id)).filter((app): app is Shell.App => app !== null);
        const runningOnly = this.appSystem.get_running().filter(app => {
            const id = app.get_id();
            return !!id && !favoriteSet.has(id);
        });
        for (const app of favorites)
            this.addApp(app, app.get_state() === Shell.AppState.RUNNING);

        if (favorites.length > 0 && runningOnly.length > 0)
            this.addSeparator();
        for (const app of runningOnly)
            this.addApp(app, true);

        if (favorites.length + runningOnly.length > 0)
            this.addSeparator();
        const launcher = new St.Button({
            style_class: 'theme-my-gnome-dock-button',
            can_focus: true,
            track_hover: true,
            child: new St.Icon({ icon_name: 'view-app-grid-symbolic', icon_size: this.iconSize }),
            accessible_name: 'Show Applications',
        });
        launcher.set_size(this.iconSize + BUTTON_PADDING * 4, this.iconSize + BUTTON_PADDING * 4);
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

    addSeparator(): void {
        const horizontal = this.positionName === 'bottom';
        const separator = new St.Widget({
            style_class: 'theme-my-gnome-dock-separator',
            width: horizontal ? 1 : Math.round(this.iconSize * 0.72),
            height: horizontal ? Math.round(this.iconSize * 0.72) : 1,
        });
        this.dock.add_child(separator);
    }

    addApp(app: Shell.App, running: boolean): void {
        const icon = app.get_icon();
        if (!icon)
            return;
        const content = new St.BoxLayout({ orientation: Clutter.Orientation.VERTICAL, style_class: 'theme-my-gnome-dock-button-content' });
        content.add_child(new St.Icon({ gicon: icon, icon_size: this.iconSize }));
        const indicator = new St.Widget({
            style_class: 'theme-my-gnome-dock-indicator',
            width: INDICATOR_SIZE,
            height: INDICATOR_SIZE,
            opacity: running ? 255 : 0,
            x_align: Clutter.ActorAlign.CENTER,
        });
        content.add_child(indicator);
        const button = new St.Button({
            style_class: 'theme-my-gnome-dock-button',
            can_focus: true,
            track_hover: true,
            child: content,
            accessible_name: app.get_name(),
        });
        button.set_size(this.iconSize + BUTTON_PADDING * 4, this.iconSize + BUTTON_PADDING * 2 + INDICATOR_SIZE + 1);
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
        if (!this.enabled || !this.autoHide || Main.overview.visible)
            return;
        this.cancelHide();
        this.revealed = true;
        this.updateVisibility();
    }

    scheduleHide(): void {
        if (!this.autoHide || !this.revealed || this.hideSource !== 0)
            return;
        this.hideSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 350, () => {
            this.hideSource = 0;
            if (this.pointerInsideDockArea())
                return GLib.SOURCE_REMOVE;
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

    private trackWindow(window: Meta.Window): void {
        if (this.trackedWindows.has(window))
            return;
        this.trackedWindows.add(window);
        for (const signal of ['position-changed', 'size-changed', 'workspace-changed', 'notify::minimized', 'notify::fullscreen'])
            this.connect(window, signal, () => this.updateVisibility());
        this.connectOnce(window, 'unmanaged', () => {
            this.trackedWindows.delete(window);
            this.updateVisibility();
            this.refresh();
        });
    }

    private isDockAreaOccupied(): boolean {
        if (!this.enabled || Main.overview.visible)
            return false;
        const currentWorkspace = global.workspace_manager.get_active_workspace();
        for (const window of global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null)) {
            const type = window.get_window_type();
            if (![Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY].includes(type))
                continue;
            if (window.minimized || !window.showing_on_its_workspace())
                continue;
            const workspace = window.get_workspace();
            if (workspace !== currentWorkspace && !window.is_on_all_workspaces())
                continue;
            const frame = window.get_frame_rect();
            if (frame.x < this.dockRect.x + this.dockRect.width
                && frame.x + frame.width > this.dockRect.x
                && frame.y < this.dockRect.y + this.dockRect.height
                && frame.y + frame.height > this.dockRect.y)
                return true;
        }
        return false;
    }

    private pointerInsideDockArea(): boolean {
        const [x, y] = global.get_pointer();
        const withinDock = x >= this.dockRect.x && x <= this.dockRect.x + this.dockRect.width
            && y >= this.dockRect.y && y <= this.dockRect.y + this.dockRect.height;
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return withinDock;
        const withinRevealEdge = this.positionName === 'bottom'
            ? y >= monitor.y + monitor.height - 4
            : this.positionName === 'right' ? x >= monitor.x + monitor.width - 4 : x <= monitor.x + 4;
        return withinDock || withinRevealEdge;
    }

    private startPointerMonitor(): void {
        if (this.pointerSource !== 0)
            return;
        this.pointerSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
            if (!this.enabled || !this.autoHide || !this.revealed) {
                this.pointerSource = 0;
                return GLib.SOURCE_REMOVE;
            }
            if (this.pointerInsideDockArea())
                this.cancelHide();
            else
                this.scheduleHide();
            return GLib.SOURCE_CONTINUE;
        });
    }

    private cancelPointerMonitor(): void {
        if (this.pointerSource === 0)
            return;
        GLib.source_remove(this.pointerSource);
        this.pointerSource = 0;
    }

    private syncOverviewDash(): void {
        const dash = Main.overview.dash;
        if (this.enabled) {
            if (this.overviewDashWasVisible === null)
                this.overviewDashWasVisible = dash.visible;
            dash.visible = false;
        } else {
            this.restoreOverviewDash();
        }
    }

    private keepOverviewDashHidden(): void {
        if (this.enabled)
            Main.overview.dash.visible = false;
    }

    private attachDock(onTop: boolean): void {
        if (this.dockOnTopChrome === onTop)
            return;
        Main.layoutManager.removeChrome(this.dock);
        if (onTop)
            Main.layoutManager.addTopChrome(this.dock, { affectsStruts: false, trackFullscreen: true });
        else
            Main.layoutManager.addChrome(this.dock, { affectsStruts: false, trackFullscreen: true });
        this.dockOnTopChrome = onTop;
    }

    private restoreOverviewDash(): void {
        if (this.overviewDashWasVisible === null)
            return;
        Main.overview.dash.visible = this.overviewDashWasVisible;
        this.overviewDashWasVisible = null;
    }

    private scheduleOverviewUpdate(): void {
        this.cancelOverviewUpdate();
        this.overviewUpdateSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
            this.overviewUpdateSource = 0;
            this.updateVisibility();
            return GLib.SOURCE_REMOVE;
        });
    }

    private cancelOverviewUpdate(): void {
        if (this.overviewUpdateSource === 0)
            return;
        GLib.source_remove(this.overviewUpdateSource);
        this.overviewUpdateSource = 0;
    }
}
