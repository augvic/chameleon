import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { Composition } from '../../../composition/index.js';
import { MAX_BORDER_COLORS } from '../../../palette/index.js';
import { colorButton, draftPage } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

type Field = 'focused' | 'unfocused';

/** The borders Tiling My GNOME draws around windows: one color, or a gradient of several. */
export function windowBordersPage(context: PageContext, root: Composition): Adw.PreferencesPage {
    const page = draftPage(context, _('Window Borders'), 'theme-my-gnome-borders-symbolic');
    if (!root.tilingSettings.isAvailable()) {
        page.add(new Adw.PreferencesGroup({ title: _('Window Borders'), description: _('Install Tiling My GNOME to draw colored borders around windows.') }));
        return page;
    }
    const sections = ([['focused', _('Focused window'), _('The window you are typing in.')], ['unfocused', _('Other windows'), _('Every window that is not focused.')]] as const)
        .map(([field, title, description]) => section(context, field, title, description));
    for (const group of sections)
        page.add(group.group);
    context.draft.connect('replaced', () => sections.forEach(group => group.refresh()));
    return page;
}

function section(context: PageContext, field: Field, title: string, description: string) {
    const group = new Adw.PreferencesGroup({ title, description });
    const accent = new Gtk.Button({ label: _('Use the accent color'), css_classes: ['flat'], valign: Gtk.Align.CENTER });
    group.header_suffix = accent;
    const row = new Adw.ActionRow({ title: _('Colors'), subtitle: _('Several colors make a gradient') });
    const box = new Gtk.Box({ spacing: 6, valign: Gtk.Align.CENTER });
    row.add_suffix(box);
    group.add(row);
    const set = (colors: string[]) => {
        context.draft.edit(appearance => {
            appearance.windowBorders[field] = colors;
        });
        refresh();
    };
    accent.connect('clicked', () => set([context.draft.appearance.colors.accent]));
    const refresh = () => {
        for (let child = box.get_first_child(); child !== null; child = box.get_first_child())
            box.remove(child);
        const colors = [...context.draft.appearance.windowBorders[field]];
        colors.forEach((color, index) => box.append(colorButton(color, _('Border color'), picked => {
            colors[index] = picked;
            context.draft.edit(appearance => {
                appearance.windowBorders[field] = [...colors];
            });
        }).button));
        if (colors.length > 0) {
            const remove = new Gtk.Button({ icon_name: 'list-remove-symbolic', tooltip_text: _('Remove the last color'), css_classes: ['flat'] });
            remove.connect('clicked', () => set(colors.slice(0, -1)));
            box.append(remove);
        }
        if (colors.length < MAX_BORDER_COLORS) {
            const add = new Gtk.Button({ icon_name: 'list-add-symbolic', tooltip_text: _('Add a color'), css_classes: ['flat'] });
            add.connect('clicked', () => set([...colors, colors[colors.length - 1] ?? context.draft.appearance.colors.accent]));
            box.append(add);
        }
    };
    refresh();
    return { group, refresh };
}
