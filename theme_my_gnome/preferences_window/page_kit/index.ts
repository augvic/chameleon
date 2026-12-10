import Adw from 'gi://Adw';
import Gdk from 'gi://Gdk';
import Gtk from 'gi://Gtk';

import type { Draft } from '../draft/index.js';
import { _ } from '../../translation/index.js';

/** What every page shares: the draft, applying it, and telling the user about problems. */
export interface PageContext {
    readonly draft: Draft;
    apply(): void;
    toast(message: string): void;
    /** Runs an action, turning its failure into a toast instead of an exception. */
    attempt<Result>(action: () => Result): Result | undefined;
    readonly window: Gtk.Window;
}

/**
 * A page with a banner that always offers to apply the draft: its changes, or the same look again, which fixes what
 * did not take (an app that kept the old colors, a setting something else changed).
 */
export function draftPage(context: PageContext, title: string, iconName: string): Adw.PreferencesPage {
    const banner = new Adw.Banner({ revealed: true });
    const show = () => {
        const pending = context.draft.pending;
        banner.title = pending ? _('Changes not applied yet') : _('Something did not take? Apply the look again.');
        banner.button_label = pending ? _('Apply') : _('Apply again');
        banner.button_style = pending ? Adw.BannerButtonStyle.SUGGESTED : Adw.BannerButtonStyle.DEFAULT;
    };
    show();
    banner.connect('button-clicked', () => context.apply());
    context.draft.connect('changed', show);
    return new Adw.PreferencesPage({ title, icon_name: iconName, banner });
}

/** A combo row over labelled values, calling back with the value chosen. */
export function choiceRow(title: string, choices: readonly (readonly [string, string])[], selected: string, chosen: (value: string) => void, subtitle = ''): Adw.ComboRow {
    const row = new Adw.ComboRow({ title, subtitle, model: Gtk.StringList.new(choices.map(([, label]) => label)) });
    row.selected = Math.max(0, choices.findIndex(([value]) => value === selected));
    row.connect('notify::selected', () => {
        const choice = choices[row.selected];
        if (choice !== undefined && choice[0] !== selected) {
            selected = choice[0];
            chosen(choice[0]);
        }
    });
    return row;
}

/** Replaces a group's rows, for pages whose lists change. */
export function refill(group: Adw.PreferencesGroup, rows: readonly Gtk.Widget[], previous: Gtk.Widget[]): Gtk.Widget[] {
    for (const row of previous)
        group.remove(row);
    for (const row of rows)
        group.add(row);
    return [...rows];
}

/** A color button showing a #rrggbb color, calling back with the one picked. */
export function colorButton(color: string, picked: (color: string) => void): Gtk.ColorDialogButton {
    const button = new Gtk.ColorDialogButton({ dialog: new Gtk.ColorDialog({ with_alpha: false }), valign: Gtk.Align.CENTER });
    const rgba = new Gdk.RGBA();
    rgba.parse(color);
    button.rgba = rgba;
    button.connect('notify::rgba', () => picked(toHex(button.rgba)));
    return button;
}

export function toHex(rgba: Gdk.RGBA): string {
    return `#${[rgba.red, rgba.green, rgba.blue].map(channel => Math.round(channel * 255).toString(16).padStart(2, '0')).join('')}`;
}

/** A round patch of color. */
export function swatch(color: string, size: number): Gtk.DrawingArea {
    const rgba = new Gdk.RGBA();
    rgba.parse(color);
    const area = new Gtk.DrawingArea({ content_width: size, content_height: size, valign: Gtk.Align.CENTER, tooltip_text: color });
    area.set_draw_func((_area, cr: CairoContext, width: number, height: number) => {
        cr.arc(width / 2, height / 2, Math.min(width, height) / 2 - 0.5, 0, 2 * Math.PI);
        cr.setSourceRGBA(rgba.red, rgba.green, rgba.blue, 1);
        cr.fillPreserve();
        cr.setSourceRGBA(0.5, 0.5, 0.5, 0.35);
        cr.setLineWidth(1);
        cr.stroke();
        cr.$dispose();
    });
    return area;
}

/** The part of a cairo context drawing a swatch uses. */
interface CairoContext {
    arc(x: number, y: number, radius: number, start: number, end: number): void;
    setSourceRGBA(red: number, green: number, blue: number, alpha: number): void;
    fillPreserve(): void;
    setLineWidth(width: number): void;
    stroke(): void;
    $dispose(): void;
}
