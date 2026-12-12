import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Mtk from 'gi://Mtk';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as AppFavorites from 'resource:///org/gnome/shell/ui/appFavorites.js';
import { AppMenu } from 'resource:///org/gnome/shell/ui/appMenu.js';
import * as DND from 'resource:///org/gnome/shell/ui/dnd.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Overview from 'resource:///org/gnome/shell/ui/overview.js';
import { PopupMenuManager } from 'resource:///org/gnome/shell/ui/popupMenu.js';

const ENABLED = 'native-dock-enabled';
const POSITION = 'native-dock-position';
const AUTO_HIDE = 'native-dock-auto-hide';
const ICON_SIZE = 'native-dock-icon-size';
const RADIUS = 'native-dock-radius';
const DOCK_PADDING = 6;
const DOCK_SPACING = 4;
// Same box as GNOME's overview dash (as Grid My Gnome floats it): 6 px around the dock and each button 12 px taller
// than wide, the icon centred with the running dots in the strip under it, so the dock is the icon size + 36 px tall
// (68 px with 32 px icons).
const BUTTON_PADDING = 6;
const DOT_AREA = 12;
// Half the dots' strip above the icon centres it in the button (12 px above and under it, past the 6 px padding); the
// dots sit 2 px under the icon, in the space below it.
const ICON_OFFSET = DOT_AREA / 2;
const DOT_GAP = 2;
const INDICATOR_SIZE = 4;
const INDICATOR_SPACING = 3;
const MAX_INDICATORS = 4;
// Gap between the dock and the screen edge: the overview dash's bottom margin.
const EDGE_MARGIN = 12;
const LABEL_GAP = 8;
// The buttons' own corner radius (stylesheet.css); the ones at the dock's ends follow the dock's corners instead.
const BUTTON_RADIUS = 12;
// GNOME's own launch feedback (iconGrid.js): the icon grows to 3× and fades out in 250 ms.
const LAUNCH_SCALE = 3;
const LAUNCH_TIME = 250;
const ICON_IN_TIME = 200;

interface AppItem {
    app: Shell.App;
    button: St.Button;
    icon: Clutter.Actor;
    dots: St.BoxLayout;
    /** GNOME's own app menu, made the first time it is asked for. */
    menu: AppMenu | null;
}

/** What a dragged icon carries (GNOME's AppIcon, or a dock button): the app. */
interface DragSource {
    app?: unknown;
}

/** Overview signals for an app icon being dragged; Main.overview is no GObject in the typings. */
type ItemDrag = { beginItemDrag(source: object): void; endItemDrag(source: object): void; cancelledItemDrag(source: object): void };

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
    /** Windows given the dock as where they minimize to, so it can be taken back. */
    private readonly iconGeometryWindows = new Set<Meta.Window>();
    private readonly windowTracker = Shell.WindowTracker.get_default();
    private readonly items = new Map<string, AppItem>();
    private readonly activeApps = new Map<string, Shell.App>();
    private readonly label: St.Label;
    private runningOrder: string[] = [];
    private separators: (St.Widget | null)[] = [null, null];
    private launcher: St.Button | null = null;
    private builtFor = '';
    private refreshSource = 0;
    private appsOpenedFromDesktop = false;
    private destroyed = false;
    private enabled = false;
    private autoHide = false;
    private positionName: 'left' | 'right' | 'bottom' = 'left';
    private iconSize = 48;
    private radius = 20;
    private revealed = false;
    private hideSource = 0;
    private pointerSource = 0;
    private overviewUpdateSource = 0;
    /** The update of the dock's visibility queued for the next frame. */
    private visibilityLater = 0;
    private visibilityTarget: boolean | null = null;
    private overviewDashWasVisible: boolean | null = null;
    private dockRect: DockRect = { x: 0, y: 0, width: 0, height: 0 };
    /** Between the overview's `hiding` and `hidden`: the dock already acts as on the desktop. */
    private leavingOverview = false;
    /** An app icon being dragged, from the dock or the app grid: the dock stays shown under it. */
    private dragging = false;
    private dragMonitor: DND.DragMonitor | null = null;
    /** The gap where a dragged app would land, and its place among the favorites. */
    private dragPlaceholder: St.Widget | null = null;
    private dragPlaceholderPos = -1;
    /** The open app menu: the dock stays shown under it. */
    private openMenu: AppMenu | null = null;
    private readonly menuManager: PopupMenuManager;

    constructor(private readonly settings: Gio.Settings) {
        this.dock = new St.BoxLayout({
            name: 'theme-my-gnome-native-dock',
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'theme-my-gnome-native-dock',
            reactive: false,
            track_hover: true,
            visible: false,
        });
        this.menuManager = new PopupMenuManager(this.dock);
        this.revealBar = new St.Widget({ name: 'theme-my-gnome-dock-edge', reactive: false, track_hover: true, visible: false });
        // DND looks for a drop target in the actors under the pointer and their parents, through `_delegate`.
        (this.dock as unknown as { _delegate: object })._delegate = {
            handleDragOver: (source: DragSource, _actor: Clutter.Actor, x: number, y: number) => this.handleDragOver(source, x, y),
            acceptDrop: (source: DragSource) => this.acceptDrop(source),
        };
        Main.layoutManager.addChrome(this.dock, { affectsStruts: false, trackFullscreen: true });
        Main.layoutManager.addChrome(this.revealBar, { trackFullscreen: true });
        this.label = new St.Label({ style_class: 'dash-label', visible: false, opacity: 0 });
        Main.uiGroup.add_child(this.label);
        // The Shell destroys its chrome on shutdown without disabling extensions: drop any rebuild still queued.
        this.dock.connect('destroy', () => {
            this.destroyed = true;
            this.cancelRefresh();
            this.cancelQueuedVisibility();
        });
        for (const app of this.appSystem.get_running())
            this.activeApps.set(app.get_id(), app);
        this.connect(settings, `changed::${ENABLED}`, () => this.updateEnabled());
        this.connect(settings, `changed::${POSITION}`, () => this.updateSettings());
        this.connect(settings, `changed::${AUTO_HIDE}`, () => this.updateSettings());
        this.connect(settings, `changed::${ICON_SIZE}`, () => this.updateSettings());
        this.connect(settings, `changed::${RADIUS}`, () => {
            this.radius = settings.get_int(RADIUS);
            this.roundEndButtons();
        });
        this.radius = settings.get_int(RADIUS);
        this.connect(this.shellSettings, 'changed::favorite-apps', () => this.scheduleRefresh());
        this.connect(this.appSystem, 'installed-changed', () => this.scheduleRefresh());
        this.connect(this.appSystem as unknown as GObject.Object, 'app-state-changed', (_system, app: Shell.App) => {
            // Apps launched by the Shell stay STARTING until their startup notification ends, which can take seconds:
            // list them right away instead of waiting for RUNNING, as Dash to Dock does.
            if (app.get_state() === Shell.AppState.STOPPED)
                this.activeApps.delete(app.get_id());
            else
                this.activeApps.set(app.get_id(), app);
            this.scheduleRefresh();
        });
        this.connect(this.windowTracker as unknown as GObject.Object, 'tracked-windows-changed', () => this.scheduleRefresh());
        this.connect(this.windowTracker as unknown as GObject.Object, 'notify::focus-app', () => this.updateItemStates());
        this.connect(this.showAppsButton() as unknown as GObject.Object, 'notify::checked', () => this.syncLauncherChecked());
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
        // The Shell shows chrome that tracks fullscreen again whenever nothing is fullscreen (the overview coming and
        // going included): a hidden dock, see-through but still under the pointer, showed its labels and took clicks.
        this.connect(this.dock, 'notify::visible', () => {
            if (this.visibilityTarget === false && this.dock.visible && this.dock.get_transition('opacity') === null)
                this.dock.visible = false;
        });
        this.connect(Main.overview.dash as unknown as GObject.Object, 'notify::visible', () => {
            if (this.enabled && Main.overview.visible && Main.overview.dash.visible)
                Main.overview.dash.visible = false;
        });
        this.connect(global.display, 'window-created', (_display, window) => {
            this.trackWindow(window as Meta.Window);
            this.scheduleRefresh();
            this.updateVisibility();
        });
        this.connect(global.display, 'restacked', () => this.queueVisibility());
        this.connect(global.workspace_manager, 'active-workspace-changed', () => this.updateVisibility());
        this.connect(Main.layoutManager, 'monitors-changed', () => this.position());
        this.connect(Main.overview as unknown as GObject.Object, 'item-drag-begin', () => this.beginDrag());
        this.connect(Main.overview as unknown as GObject.Object, 'item-drag-end', () => this.endDrag());
        this.connect(Main.overview as unknown as GObject.Object, 'item-drag-cancelled', () => this.endDrag());
        this.connect(Main.overview as unknown as GObject.Object, 'showing', () => {
            this.leavingOverview = false;
            this.openMenu?.close();
            this.hideLabel();
            this.revealed = false;
            this.cancelHide();
            this.cancelPointerMonitor();
            this.cancelOverviewUpdate();
            this.keepOverviewDashHidden();
            this.updateVisibility();
        });
        this.connect(Main.overview as unknown as GObject.Object, 'hiding', () => {
            // The dock goes to how the desktop has it while the overview leaves, done by the time it is gone.
            this.leavingOverview = true;
            this.openMenu?.close();
            this.hideLabel();
            if (this.pointerInsideDockArea())
                this.reveal();
            this.updateVisibility(Overview.ANIMATION_TIME);
            // `hiding` fires before overview.visible becomes false; retry after the transition so the dock can return.
            this.scheduleOverviewUpdate();
        });
        this.connect(Main.overview as unknown as GObject.Object, 'hidden', () => {
            this.leavingOverview = false;
            this.appsOpenedFromDesktop = false;
            this.syncLauncherChecked();
            // Leaving the overview with the pointer on the dock keeps a hiding dock shown, like Dash to Dock.
            if (this.pointerInsideDockArea())
                this.reveal();
        });
        for (const window of global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null))
            this.trackWindow(window);
        this.updateEnabled();
    }

    disable(): void {
        this.connections.forEach(([object, id]) => object.disconnect(id));
        this.connections.length = 0;
        this.cancelQueuedVisibility();
        this.clearIconGeometry();
        this.trackedWindows.clear();
        this.cancelHide();
        this.cancelPointerMonitor();
        this.cancelOverviewUpdate();
        this.cancelRefresh();
        this.endDrag();
        this.dock.remove_all_transitions();
        this.restoreOverviewDash();
        Main.layoutManager.removeChrome(this.dock);
        Main.layoutManager.removeChrome(this.revealBar);
        this.dock.destroy();
        this.revealBar.destroy();
        this.label.destroy();
        this.items.clear();
        this.activeApps.clear();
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
        if (!this.enabled)
            this.clearIconGeometry();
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
        // A new icon size or orientation rebuilds every icon, the app-grid button included.
        if (this.enabled && this.builtFor !== this.buildKey())
            this.refresh();
        this.position();
        this.updateVisibility();
    }

    /** The overview is shown and not on its way out. */
    private inOverview(): boolean {
        return Main.overview.visible && !this.leavingOverview;
    }

    updateVisibility(duration = 180): void {
        if (this.destroyed)
            return;
        const inOverview = this.inOverview();
        if (inOverview)
            this.keepOverviewDashHidden();
        const hasWindowInDockArea = !inOverview && !this.autoHide && this.isDockAreaOccupied();
        const shouldShowDock = this.enabled && (inOverview || this.revealed || this.dragging || this.openMenu !== null || (!this.autoHide && !hasWindowInDockArea));
        // The screen edge reveals the dock whenever it is out of the way: auto-hidden, or pushed off by a window.
        const showRevealBar = this.enabled && !inOverview && (this.autoHide || hasWindowInDockArea);
        this.revealBar.visible = showRevealBar;
        // Both are chrome that tracks fullscreen: the Shell shows them again whenever nothing is fullscreen (opening
        // the overview included), whatever `visible` was set here. Hidden, they must not take the pointer, or the
        // see-through dock steals the hover from what is under it (the overview's dash, at the bottom).
        this.revealBar.reactive = showRevealBar;
        this.dock.reactive = shouldShowDock;

        if (this.visibilityTarget === shouldShowDock)
            return;
        this.visibilityTarget = shouldShowDock;
        if (!shouldShowDock)
            this.hideLabel();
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
                duration,
                mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
            if (this.revealed && !inOverview)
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
            duration,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            // Also when the fade was cut short: unless the dock was asked back meanwhile, it stays hidden.
            onStopped: () => {
                if (this.visibilityTarget === false)
                    this.dock.visible = false;
            },
        });
    }

    shouldShowDock(): boolean {
        return this.enabled && (this.inOverview() || this.revealed || this.dragging || this.openMenu !== null || (!this.autoHide && !this.isDockAreaOccupied()));
    }

    /**
     * Where the dock comes from and goes to as it fades: its own place. The blur behind it reads the screen at the
     * blur's own coarse resolution, and a dock sliding over a still, thin, bright line (a window's border) would
     * flash in the line's color while it moves; part off screen, it would also blur in whatever was behind it the
     * last time it was shown there.
     */
    hiddenPosition(): { x: number; y: number } {
        return { x: 0, y: 0 };
    }

    position(): void {
        if (this.destroyed)
            return;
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
            : this.positionName === 'right' ? monitor.x + monitor.width - dockWidth - EDGE_MARGIN : monitor.x + EDGE_MARGIN;
        const y = horizontal
            ? monitor.y + monitor.height - dockHeight - EDGE_MARGIN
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

    scheduleRefresh(): void {
        if (this.refreshSource !== 0 || this.destroyed)
            return;
        // Several signals arrive together when an app starts; one rebuild in the next idle covers them all.
        this.refreshSource = GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
            this.refreshSource = 0;
            this.refresh();
            return GLib.SOURCE_REMOVE;
        });
    }

    cancelRefresh(): void {
        if (this.refreshSource === 0)
            return;
        GLib.source_remove(this.refreshSource);
        this.refreshSource = 0;
    }

    /** Reconciles the dock's icons with favorites and open apps, keeping existing icons so their animations survive. */
    refresh(): void {
        this.cancelRefresh();
        if (!this.enabled || this.destroyed)
            return;
        // The next drag motion puts it back where it belongs among the new icons.
        this.clearDragPlaceholder();
        if (this.builtFor !== this.buildKey())
            this.clearItems();
        const animateNew = this.dock.get_n_children() > 0;

        const favoriteIds = this.shellSettings.get_strv('favorite-apps');
        const favorites = favoriteIds.map(id => this.appSystem.lookup_app(id)).filter((app): app is Shell.App => app !== null);
        const favoriteSet = new Set(favorites.map(app => app.get_id()));
        const runningOnly = this.runningApps().filter(app => !favoriteSet.has(app.get_id()));

        const wanted: Clutter.Actor[] = [];
        const kept = new Set<string>();
        for (const app of [...favorites, ...runningOnly]) {
            if (kept.has(app.get_id()))
                continue;
            kept.add(app.get_id());
            if (favorites.length > 0 && app === runningOnly[0])
                wanted.push(this.separator(0));
            wanted.push(this.appItem(app, animateNew).button);
        }
        if (kept.size > 0)
            wanted.push(this.separator(1));
        wanted.push(this.ensureLauncher());

        for (const [id, item] of this.items) {
            if (kept.has(id))
                continue;
            item.button.destroy();
            this.items.delete(id);
        }
        this.separators = this.separators.map(separator => {
            if (separator && !wanted.includes(separator)) {
                separator.destroy();
                return null;
            }
            return separator;
        });
        wanted.forEach((actor, index) => {
            if (actor.get_parent() !== this.dock)
                this.dock.insert_child_at_index(actor, index);
            else if (this.dock.get_child_at_index(index) !== actor)
                this.dock.set_child_at_index(actor, index);
        });
        this.updateItemStates();
        this.roundEndButtons();
        this.position();
    }

    /**
     * Hover and focus backgrounds of the first and last button follow the dock's own rounded corners on the dock's
     * outer side, so a large dock radius no longer lets their square corners poke out of the dock.
     */
    private roundEndButtons(): void {
        const buttons = this.dock.get_children().filter((child): child is St.Button => child instanceof St.Button);
        const first = buttons[0];
        const last = buttons[buttons.length - 1];
        const size = this.iconSize + BUTTON_PADDING * 2;
        const outer = Math.round(Math.max(BUTTON_RADIUS, Math.min(this.radius - DOCK_PADDING, size / 2)));
        const r = BUTTON_RADIUS;
        // St's order: top-left, top-right, bottom-right, bottom-left.
        const horizontal = this.positionName === 'bottom';
        const firstCorners = horizontal ? [outer, r, r, outer] : [outer, outer, r, r];
        const lastCorners = horizontal ? [r, outer, outer, r] : [r, r, outer, outer];
        for (const button of buttons) {
            const corners = button === first && button === last
                ? [outer, outer, outer, outer]
                : button === first ? firstCorners : button === last ? lastCorners : null;
            button.style = corners ? `border-radius: ${corners.map(corner => `${corner}px`).join(' ')};` : null;
        }
    }

    /** Open apps in the order they first appeared, the ones still starting and window-backed ones included. */
    private runningApps(): Shell.App[] {
        const current = new Map<string, Shell.App>();
        for (const app of this.appSystem.get_running())
            current.set(app.get_id(), app);
        for (const [id, app] of this.activeApps) {
            if (app.get_state() !== Shell.AppState.STOPPED)
                current.set(id, app);
        }
        for (const window of global.display.get_tab_list(Meta.TabList.NORMAL_ALL, null)) {
            if (window.is_skip_taskbar())
                continue;
            const app = this.windowTracker.get_window_app(window);
            if (app)
                current.set(app.get_id(), app);
        }
        this.runningOrder = this.runningOrder.filter(id => current.has(id));
        for (const id of current.keys()) {
            if (!this.runningOrder.includes(id))
                this.runningOrder.push(id);
        }
        return this.runningOrder.map(id => current.get(id)!);
    }

    private buildKey(): string {
        return `${this.iconSize}:${this.positionName}`;
    }

    private clearItems(): void {
        this.hideLabel();
        for (const item of this.items.values())
            item.button.destroy();
        this.items.clear();
        this.separators.forEach(separator => separator?.destroy());
        this.separators = [null, null];
        this.launcher?.destroy();
        this.launcher = null;
        this.builtFor = this.buildKey();
    }

    private separator(slot: number): St.Widget {
        const existing = this.separators[slot];
        if (existing)
            return existing;
        const horizontal = this.positionName === 'bottom';
        const separator = new St.Widget({
            style_class: 'theme-my-gnome-dock-separator',
            width: horizontal ? 1 : Math.round(this.iconSize * 0.72),
            height: horizontal ? Math.round(this.iconSize * 0.72) : 1,
            y_align: Clutter.ActorAlign.CENTER,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this.separators[slot] = separator;
        return separator;
    }

    /**
     * The icon at the same height in every button (as far from the button's top as its bottom) with the running dots
     * just under it, laid out top-down at fixed offsets so they never ride over the icon. Same for app icons and the
     * app-grid button, so every icon sits on one line.
     */
    private buttonContent(icon: Clutter.Actor): [St.BoxLayout, St.BoxLayout] {
        const content = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'theme-my-gnome-dock-button-content',
            y_align: Clutter.ActorAlign.START,
            style: `padding-top: ${ICON_OFFSET}px;`,
        });
        icon.x_align = Clutter.ActorAlign.CENTER;
        content.add_child(icon);
        const dots = new St.BoxLayout({
            orientation: Clutter.Orientation.HORIZONTAL,
            height: INDICATOR_SIZE,
            x_align: Clutter.ActorAlign.CENTER,
            style: `spacing: ${INDICATOR_SPACING}px; margin-top: ${DOT_GAP}px;`,
        });
        content.add_child(dots);
        return [content, dots];
    }

    private sizeButton(button: St.Button): void {
        button.set_size(this.iconSize + BUTTON_PADDING * 2, this.iconSize + BUTTON_PADDING * 2 + DOT_AREA);
    }

    private appItem(app: Shell.App, animate: boolean): AppItem {
        const existing = this.items.get(app.get_id());
        if (existing) {
            existing.app = app;
            return existing;
        }
        const icon = app.create_icon_texture(this.iconSize);
        const [content, dots] = this.buttonContent(icon);
        const button = new St.Button({
            style_class: 'theme-my-gnome-dock-button',
            can_focus: true,
            track_hover: true,
            button_mask: St.ButtonMask.PRIMARY | St.ButtonMask.MIDDLE,
            child: content,
            accessible_name: app.get_name(),
        });
        this.sizeButton(button);
        const item: AppItem = { app, button, icon, dots, menu: null };
        this.makeDraggable(item);
        // The secondary button and the menu key open the app's menu, as on the dash's icons.
        button.connect('button-press-event', (_button: St.Button, event: Clutter.Event) => {
            if (event.get_button() !== Clutter.BUTTON_SECONDARY)
                return Clutter.EVENT_PROPAGATE;
            this.popupMenu(item);
            return Clutter.EVENT_STOP;
        });
        button.connect('popup-menu', () => {
            this.popupMenu(item);
            item.menu?.actor.navigate_focus(null, St.DirectionType.TAB_FORWARD, false);
        });
        button.connect('destroy', () => item.menu?.destroy());
        button.connect('clicked', (_button: St.Button, mouseButton: number) => this.activateApp(item, mouseButton));
        button.connect('notify::hover', () => {
            if (button.hover)
                this.showLabel(button, item.app.get_name());
            else
                this.hideLabel();
        });
        button.connect('scroll-event', (_button, event) => {
            const windows = item.app.get_windows();
            if (windows.length > 1) {
                const direction = event.get_scroll_direction();
                const next = direction === Clutter.ScrollDirection.DOWN ? windows[windows.length - 1] : windows[0];
                if (next)
                    Main.activateWindow(next);
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        if (animate) {
            // A new icon grows into place, like Dash to Dock's.
            button.set_pivot_point(0.5, 0.5);
            button.scale_x = 0;
            button.scale_y = 0;
            button.opacity = 0;
            button.ease({
                scaleX: 1,
                scaleY: 1,
                opacity: 255,
                duration: ICON_IN_TIME,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            });
        }
        this.items.set(app.get_id(), item);
        return item;
    }

    /** Running dots (one per window, up to four) and the focused app's highlight. */
    private updateItemStates(): void {
        // GNOME clears the focused app while shutting down, after it has destroyed the dock's buttons.
        if (this.destroyed)
            return;
        const focused = this.windowTracker.focus_app;
        for (const item of this.items.values()) {
            const state = item.app.get_state();
            const count = state === Shell.AppState.STOPPED ? 0 : Math.max(1, Math.min(MAX_INDICATORS, item.app.get_n_windows()));
            if (item.dots.get_n_children() !== count) {
                item.dots.destroy_all_children();
                for (let index = 0; index < count; index++)
                    item.dots.add_child(new St.Widget({ style_class: 'theme-my-gnome-dock-indicator', width: INDICATOR_SIZE, height: INDICATOR_SIZE }));
            }
            if (focused !== null && item.app === focused)
                item.button.add_style_class_name('focused');
            else
                item.button.remove_style_class_name('focused');
        }
    }

    private activateApp(item: AppItem, mouseButton: number): void {
        this.hideLabel();
        const app = item.app;
        const event = Clutter.get_current_event();
        const modifiers = event ? event.get_state() : 0;
        const openNewWindow = app.can_open_new_window()
            && app.get_state() === Shell.AppState.RUNNING
            && ((modifiers & Clutter.ModifierType.CONTROL_MASK) !== 0 || mouseButton === Clutter.BUTTON_MIDDLE);
        if (app.get_state() === Shell.AppState.STOPPED || openNewWindow)
            this.animateLaunch(item.icon);
        if (openNewWindow)
            app.open_new_window(-1);
        else
            app.activate();
        Main.overview.hide();
    }

    /** GNOME's launch feedback: a copy of the icon zooms out and fades, kept inside the monitor. */
    private animateLaunch(icon: Clutter.Actor): void {
        const monitor = Main.layoutManager.findMonitorForActor(icon);
        if (!monitor || !icon.mapped)
            return;
        const [x, y] = icon.get_transformed_position();
        const [width, height] = icon.get_transformed_size();
        const clone = new Clutter.Clone({ source: icon, reactive: false });
        clone.set_size(width, height);
        clone.set_position(x, y);
        clone.set_pivot_point(0.5, 0.5);
        Main.uiGroup.add_child(clone);
        const scaledWidth = width * LAUNCH_SCALE;
        const scaledHeight = height * LAUNCH_SCALE;
        const scaledX = x - (scaledWidth - width) / 2;
        const scaledY = y - (scaledHeight - height) / 2;
        const containedX = Math.max(monitor.x, Math.min(scaledX, monitor.x + monitor.width - scaledWidth));
        const containedY = Math.max(monitor.y, Math.min(scaledY, monitor.y + monitor.height - scaledHeight));
        clone.ease({
            scaleX: LAUNCH_SCALE,
            scaleY: LAUNCH_SCALE,
            translationX: containedX - scaledX,
            translationY: containedY - scaledY,
            opacity: 0,
            duration: LAUNCH_TIME,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: () => clone.destroy(),
        });
    }

    private ensureLauncher(): St.Button {
        if (this.launcher)
            return this.launcher;
        const icon = new St.Icon({
            icon_name: 'view-app-grid-symbolic',
            icon_size: this.iconSize,
            width: this.iconSize,
            height: this.iconSize,
            style_class: 'theme-my-gnome-dock-launcher-icon',
        });
        const [content] = this.buttonContent(icon);
        const launcher = new St.Button({
            style_class: 'theme-my-gnome-dock-button theme-my-gnome-dock-launcher',
            can_focus: true,
            track_hover: true,
            child: content,
            accessible_name: 'Show Applications',
        });
        this.sizeButton(launcher);
        launcher.connect('clicked', () => this.toggleApplications());
        launcher.connect('notify::hover', () => {
            if (launcher.hover)
                this.showLabel(launcher, 'Show Applications');
            else
                this.hideLabel();
        });
        this.launcher = launcher;
        this.syncLauncherChecked();
        return launcher;
    }

    private showAppsButton(): St.Button {
        return (Main.overview.dash as unknown as { showAppsButton: St.Button }).showAppsButton;
    }

    /**
     * Opens the app grid from anywhere and closes it again: back to the desktop when it was opened from the desktop,
     * back to the window overview when it was opened from there, as Dash to Dock does.
     */
    toggleApplications(): void {
        this.hideLabel();
        const showApps = this.showAppsButton();
        if (!Main.overview.visible) {
            this.appsOpenedFromDesktop = true;
            Main.overview.showApps();
            return;
        }
        if (!showApps.checked) {
            // overview.showApps() returns early while the overview is shown; the dash's toggle switches the page.
            showApps.checked = true;
            return;
        }
        if (this.appsOpenedFromDesktop)
            Main.overview.hide();
        else
            showApps.checked = false;
    }

    private syncLauncherChecked(): void {
        if (this.launcher)
            this.launcher.checked = Main.overview.visible && this.showAppsButton().checked;
    }

    private showLabel(button: St.Button, text: string): void {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor || !button.mapped)
            return;
        this.label.text = text;
        Main.uiGroup.set_child_above_sibling(this.label, null);
        this.label.remove_all_transitions();
        this.label.show();
        const [x, y] = button.get_transformed_position();
        const [width, height] = button.get_transformed_size();
        const [, labelWidth] = this.label.get_preferred_width(-1);
        const [, labelHeight] = this.label.get_preferred_height(-1);
        let labelX: number;
        let labelY: number;
        if (this.positionName === 'bottom') {
            labelX = x + (width - labelWidth) / 2;
            labelY = this.dockRect.y - labelHeight - LABEL_GAP;
        } else {
            labelY = y + (height - labelHeight) / 2;
            labelX = this.positionName === 'right'
                ? this.dockRect.x - labelWidth - LABEL_GAP
                : this.dockRect.x + this.dockRect.width + LABEL_GAP;
        }
        labelX = Math.max(monitor.x, Math.min(labelX, monitor.x + monitor.width - labelWidth));
        labelY = Math.max(monitor.y, Math.min(labelY, monitor.y + monitor.height - labelHeight));
        this.label.set_position(Math.round(labelX), Math.round(labelY));
        this.label.ease({ opacity: 255, duration: 150, mode: Clutter.AnimationMode.EASE_OUT_QUAD });
    }

    private hideLabel(): void {
        if (!this.label.visible)
            return;
        this.label.ease({
            opacity: 0,
            duration: 100,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => this.label.hide(),
        });
    }

    /** Shows a dock that is out of the way (auto-hidden, or hidden by a window) until the pointer leaves it. */
    reveal(): void {
        if (!this.enabled || this.inOverview() || (!this.autoHide && !this.isDockAreaOccupied()))
            return;
        this.cancelHide();
        this.revealed = true;
        this.updateVisibility();
    }

    scheduleHide(): void {
        if (!this.revealed || this.dragging || this.openMenu !== null || this.hideSource !== 0)
            return;
        this.hideSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 350, () => {
            this.hideSource = 0;
            if (this.dragging || this.openMenu !== null || this.pointerInsideDockArea())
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

    /**
     * The button can be dragged to another place in the dock, as in GNOME's dash: the dragged icon is a copy of the
     * app's, while the button fades where it was.
     */
    private makeDraggable(item: AppItem): void {
        const delegate = {
            get app() {
                return item.app;
            },
            getDragActor: () => item.app.create_icon_texture(this.iconSize),
            getDragActorSource: () => item.icon,
        };
        (item.button as unknown as { _delegate: object })._delegate = delegate;
        const draggable = DND.makeDraggable(item.button, { timeoutThreshold: 200 });
        const overview = Main.overview as unknown as ItemDrag;
        draggable.connect('drag-begin', () => {
            item.button.set_pivot_point(0.5, 0.5);
            item.button.ease({ scaleX: 0.5, scaleY: 0.5, opacity: 0, duration: 150, mode: Clutter.AnimationMode.EASE_OUT_QUAD });
            overview.beginItemDrag(delegate);
        });
        draggable.connect('drag-cancelled', () => overview.cancelledItemDrag(delegate));
        draggable.connect('drag-end', () => {
            item.button.ease({ scaleX: 1, scaleY: 1, opacity: 255, duration: 150, mode: Clutter.AnimationMode.EASE_OUT_QUAD });
            overview.endItemDrag(delegate);
        });
    }

    /**
     * GNOME's own app menu, as the dash shows it: the app's windows, New Window and the app's own actions, pin or
     * unpin, App Details and Quit. It opens beside the dock, away from the screen's edge.
     */
    private popupMenu(item: AppItem): void {
        if (!this.enabled || this.destroyed)
            return;
        this.hideLabel();
        if (item.menu === null) {
            const side = this.positionName === 'bottom' ? St.Side.BOTTOM : this.positionName === 'right' ? St.Side.RIGHT : St.Side.LEFT;
            const params = { favoritesSection: true, showSingleWindows: true } as unknown as { showSingleWindow: boolean };
            const menu = new AppMenu(item.button, side, params);
            menu.setApp(item.app);
            // The menu's New Window grows the icon as launching from the dock does.
            (item.button as unknown as { animateLaunch: () => void }).animateLaunch = () => this.animateLaunch(item.icon);
            menu.connect('open-state-changed', (_menu: AppMenu, open: boolean) => {
                item.button.checked = open;
                if (open) {
                    this.openMenu = menu;
                    this.cancelHide();
                } else if (this.openMenu === menu) {
                    this.openMenu = null;
                    if (this.revealed && !this.pointerInsideDockArea())
                        this.scheduleHide();
                    this.updateVisibility();
                }
            });
            Main.uiGroup.add_child(menu.actor);
            this.menuManager.addMenu(menu);
            item.menu = menu;
        }
        item.menu.open();
    }

    /** An app icon is being dragged: the dock stays and lets go of the gap once the pointer leaves it. */
    private beginDrag(): void {
        if (this.dragging)
            return;
        this.dragging = true;
        this.hideLabel();
        this.cancelHide();
        this.dragMonitor = {
            dragMotion: event => {
                const [x, y] = [event.x, event.y];
                const { x: dockX, y: dockY, width, height } = this.dockRect;
                if (x < dockX || x > dockX + width || y < dockY || y > dockY + height)
                    this.clearDragPlaceholder();
                return DND.DragMotionResult.CONTINUE;
            },
        };
        DND.addDragMonitor(this.dragMonitor);
        this.updateVisibility();
    }

    private endDrag(): void {
        if (!this.dragging)
            return;
        this.dragging = false;
        if (this.dragMonitor !== null)
            DND.removeDragMonitor(this.dragMonitor);
        this.dragMonitor = null;
        this.clearDragPlaceholder();
        if (this.revealed)
            this.scheduleHide();
        this.updateVisibility();
    }

    private dragApp(source: DragSource): Shell.App | null {
        const app = source?.app;
        if (!(app instanceof Shell.App) || app.is_window_backed() || !global.settings.is_writable('favorite-apps'))
            return null;
        return app;
    }

    /** The favorites' buttons in the dock, in order. */
    private favoriteButtons(): St.Button[] {
        const favorites = new Set(AppFavorites.getAppFavorites().getFavorites().map(app => app.get_id()));
        return this.dock.get_children().filter((child): child is St.Button => [...this.items.values()]
            .some(item => item.button === child && favorites.has(item.app.get_id())));
    }

    /**
     * As GNOME's dash does: the gap goes between the favorites at the pointer, or after the last one past them, and
     * not next to the dragged favorite's own place.
     */
    private handleDragOver(source: DragSource, x: number, y: number): DND.DragMotionResult {
        if (!this.enabled || this.dragApp(source) === null)
            return DND.DragMotionResult.NO_DROP;
        const app = this.dragApp(source)!;
        const horizontal = this.positionName === 'bottom';
        const along = horizontal ? x : y;
        const buttons = this.favoriteButtons();
        let pos = 0;
        for (const button of buttons) {
            const box = button.get_allocation_box();
            const middle = horizontal ? (box.x1 + box.x2) / 2 : (box.y1 + box.y2) / 2;
            if (along > middle)
                pos++;
        }
        const ownPos = buttons.findIndex(button => this.items.get(app.get_id())?.button === button);
        if (ownPos !== -1 && (pos === ownPos || pos === ownPos + 1)) {
            this.clearDragPlaceholder();
            this.dragPlaceholderPos = pos;
            return DND.DragMotionResult.CONTINUE;
        }
        if (pos !== this.dragPlaceholderPos || this.dragPlaceholder === null) {
            this.clearDragPlaceholder();
            this.dragPlaceholderPos = pos;
            const size = this.iconSize + BUTTON_PADDING * 2;
            this.dragPlaceholder = new St.Widget({
                style_class: 'theme-my-gnome-dock-placeholder',
                width: horizontal ? size : size + DOT_AREA,
                height: horizontal ? size + DOT_AREA : size,
            });
            // Favorites come first in the dock: their place among them is their place in it.
            this.dock.insert_child_at_index(this.dragPlaceholder, pos);
            this.position();
        }
        return DND.DragMotionResult.MOVE_DROP;
    }

    private acceptDrop(source: DragSource): boolean {
        const app = this.dragApp(source);
        if (app === null)
            return false;
        // No gap: dropped back where it was.
        if (this.dragPlaceholder === null) {
            this.clearDragPlaceholder();
            return true;
        }
        const favorites = AppFavorites.getAppFavorites();
        const id = app.get_id();
        const isFavorite = favorites.isFavorite(id);
        const ownPos = favorites.getFavorites().findIndex(favorite => favorite.get_id() === id);
        // Counted without the dragged favorite, which leaves its place first.
        const pos = isFavorite && ownPos < this.dragPlaceholderPos ? this.dragPlaceholderPos - 1 : this.dragPlaceholderPos;
        this.clearDragPlaceholder();
        global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            if (isFavorite)
                favorites.moveFavoriteToPos(id, pos);
            else
                favorites.addFavoriteAtPos(id, pos);
            return GLib.SOURCE_REMOVE;
        });
        return true;
    }

    private clearDragPlaceholder(): void {
        this.dragPlaceholderPos = -1;
        if (this.dragPlaceholder === null)
            return;
        this.dragPlaceholder.destroy();
        this.dragPlaceholder = null;
        if (!this.destroyed)
            this.position();
    }

    private trackWindow(window: Meta.Window): void {
        if (this.trackedWindows.has(window))
            return;
        this.trackedWindows.add(window);
        // Before the minimize animation, which runs once the window has been hidden: it goes to the dock.
        this.connect(window, 'notify::minimized', () => this.setIconGeometry(window));
        // A window dragged or animated moves on every frame, sometimes several times: one look a frame is enough.
        for (const signal of ['position-changed', 'size-changed', 'workspace-changed', 'notify::minimized', 'notify::fullscreen'])
            this.connect(window, signal, () => this.queueVisibility());
        this.connectOnce(window, 'unmanaged', () => {
            this.trackedWindows.delete(window);
            this.iconGeometryWindows.delete(window);
            this.updateVisibility();
            this.scheduleRefresh();
        });
    }

    /**
     * Where the window minimizes to and comes back from: its app's icon in the dock, or the middle of the dock when it
     * has none there. Without one, GNOME shrinks the window into the screen's top-left corner, at Activities. Taken
     * from the dock's own place, so a dock hidden for now still has the window go to it.
     */
    private setIconGeometry(window: Meta.Window): void {
        if (!this.enabled || this.destroyed || this.dockRect.width === 0)
            return;
        const app = this.windowTracker.get_window_app(window);
        const icon = app ? this.items.get(app.get_id())?.icon ?? null : null;
        const offset = icon ? this.offsetInDock(icon) : null;
        const size = this.iconSize;
        const rect = new Mtk.Rectangle({
            x: Math.round(this.dockRect.x + (offset?.x ?? (this.dockRect.width - size) / 2)),
            y: Math.round(this.dockRect.y + (offset?.y ?? (this.dockRect.height - size) / 2)),
            width: size,
            height: size,
        });
        window.set_icon_geometry(rect);
        this.iconGeometryWindows.add(window);
    }

    /** The actor's place inside the dock, from the layout alone (a button growing in or bouncing does not move it). */
    private offsetInDock(actor: Clutter.Actor): { x: number; y: number } | null {
        let x = 0;
        let y = 0;
        for (let current: Clutter.Actor | null = actor; current !== this.dock; current = current.get_parent()) {
            if (current === null || !current.has_allocation())
                return null;
            const box = current.get_allocation_box();
            x += box.x1;
            y += box.y1;
        }
        return { x, y };
    }

    /** Windows minimize to Activities again, as GNOME has them do. */
    private clearIconGeometry(): void {
        for (const window of this.iconGeometryWindows)
            window.set_icon_geometry(null);
        this.iconGeometryWindows.clear();
    }

    private isDockAreaOccupied(): boolean {
        if (!this.enabled || this.inOverview())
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
            if (!this.enabled || !this.revealed) {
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

    /** Updates the dock's visibility once, before the next frame is drawn, however many windows moved meanwhile. */
    private queueVisibility(): void {
        if (this.visibilityLater !== 0 || this.destroyed)
            return;
        this.visibilityLater = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
            this.visibilityLater = 0;
            this.updateVisibility();
            return GLib.SOURCE_REMOVE;
        });
    }

    private cancelQueuedVisibility(): void {
        if (this.visibilityLater === 0)
            return;
        global.compositor.get_laters().remove(this.visibilityLater);
        this.visibilityLater = 0;
    }

    private cancelOverviewUpdate(): void {
        if (this.overviewUpdateSource === 0)
            return;
        GLib.source_remove(this.overviewUpdateSource);
        this.overviewUpdateSource = 0;
    }
}
