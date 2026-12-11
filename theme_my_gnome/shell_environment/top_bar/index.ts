import type Gio from 'gi://Gio';
import type GObject from 'gi://GObject';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const FLOATING = 'top-bar-floating';
const RADIUS = 'top-bar-radius';
const HEIGHT = 'top-bar-height';
const ISLANDS = 'top-bar-islands';
/** The height that keeps GNOME's own (2.2em of the interface font). */
const DEFAULT_HEIGHT = 32;
/** How far a floating bar is held in from the screen's top and sides. */
const GAP = 8;
/** Room an island keeps at its sides, around its first and last items. */
const ISLAND_PADDING = 4;
/** On the bar while it draws islands: SurfaceBlur blurs the islands then, and not the whole bar. */
export const ISLANDS_CLASS = 'theme-my-gnome-islands';
/** On each group of the bar drawn as an island. */
export const ISLAND_CLASS = 'theme-my-gnome-island';

/** The groups of the bar, as GNOME's panel.js names them: Activities and the like, the clock, the status icons. */
interface PanelGroups {
    _leftBox?: St.BoxLayout;
    _centerBox?: St.BoxLayout;
    _rightBox?: St.BoxLayout;
}

/**
 * Shapes GNOME Shell's top bar from the extension's settings, live: floating clear of the screen's edges with rounded
 * corners, its height, and floating islands, a background only behind each group of the bar in the bar's own color
 * (read from the theme, so it follows the scheme and its opacity). Islands are left out on the lock and login screens,
 * whose bar is see-through. Everything is inline style on the bar and its groups, taken off when disabled. Other
 * extensions style them inline too (Tray My GNOME the gap between icons): only this one's own part is ever replaced.
 */
export class TopBar {
    private readonly signals: [GObject.Object, number][] = [];
    /** What this class added to each actor's inline style, to take off again and nothing else. */
    private readonly own = new Map<St.Widget, string>();

    constructor(private readonly settings: Gio.Settings) {}

    enable(): void {
        for (const key of [FLOATING, RADIUS, HEIGHT, ISLANDS])
            this.connect(this.settings, `changed::${key}`, () => this.update());
        this.connect(Main.sessionMode as unknown as GObject.Object, 'updated', () => this.update());
        // A new stylesheet (another scheme or opacity) changes the bar's color, which the islands take.
        this.connect(St.ThemeContext.get_for_stage(global.stage), 'changed', () => this.update());
        this.update();
    }

    disable(): void {
        for (const [object, id] of this.signals)
            object.disconnect(id);
        this.signals.length = 0;
        this.reset();
    }

    private connect(object: GObject.Object, signal: string, callback: () => void): void {
        this.signals.push([object, (object as unknown as { connect(signal: string, callback: () => void): number }).connect(signal, callback)]);
    }

    private groups(): St.BoxLayout[] {
        const panel = Main.panel as unknown as PanelGroups;
        return [panel._leftBox, panel._centerBox, panel._rightBox].filter((box): box is St.BoxLayout => box !== undefined);
    }

    private reset(): void {
        this.setOwnStyle(Main.panel, '');
        Main.panel.remove_style_class_name(ISLANDS_CLASS);
        for (const group of this.groups()) {
            this.setOwnStyle(group, '');
            group.remove_style_class_name(ISLAND_CLASS);
        }
    }

    /** Replaces this class's part of the actor's inline style, after what others put there, so it wins for its own. */
    private setOwnStyle(actor: St.Widget, style: string): void {
        const previous = this.own.get(actor) ?? '';
        let others = actor.get_style() ?? '';
        if (previous !== '' && others.includes(previous))
            others = others.replace(previous, '');
        const next = `${others.trim()} ${style}`.trim();
        actor.set_style(next === '' ? null : next);
        if (style === '')
            this.own.delete(actor);
        else
            this.own.set(actor, style);
    }

    private update(): void {
        this.reset();
        const floating = this.settings.get_boolean(FLOATING);
        const radius = Math.max(0, this.settings.get_int(RADIUS));
        const height = this.settings.get_int(HEIGHT);
        const session = Main.sessionMode as unknown as { isLocked: boolean; isGreeter: boolean };
        const islands = this.settings.get_boolean(ISLANDS) && !session.isLocked && !session.isGreeter;
        const bar: string[] = [];
        if (height !== DEFAULT_HEIGHT)
            bar.push(`height: ${height}px`);
        // Islands float by themselves: held in from the edges as a floating bar is.
        if (floating || islands)
            bar.push(`margin: ${GAP}px ${GAP}px 0 ${GAP}px`, `border-radius: ${radius}px`);
        if (islands) {
            // The bar's own color, as the theme draws it, before it is taken off the bar.
            Main.panel.ensure_style();
            const color = Main.panel.get_theme_node().get_background_color();
            const background = `rgba(${color.red}, ${color.green}, ${color.blue}, ${(color.alpha / 255).toFixed(3)})`;
            bar.push('background-color: transparent', 'box-shadow: none');
            for (const group of this.groups()) {
                group.add_style_class_name(ISLAND_CLASS);
                this.setOwnStyle(group, `background-color: ${background}; border-radius: ${radius}px; padding: 0 ${ISLAND_PADDING}px;`);
            }
            Main.panel.add_style_class_name(ISLANDS_CLASS);
        }
        if (bar.length > 0)
            this.setOwnStyle(Main.panel, `${bar.join('; ')};`);
    }
}
