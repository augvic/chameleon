import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import { GNOME_ACCENTS } from '../../../palette/index.js';
import { colorButton, draftPage, swatch } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** The accent color: GNOME's own, or any color; folders take it too. */
export function accentPage(context: PageContext): Adw.PreferencesPage {
    const page = draftPage(context, _('Accent Color'), 'theme-my-gnome-accent-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Accent Color'), description: _('Buttons, selections and folder icons take it, in GTK and Qt apps.') });
    const choose = (color: string) => context.draft.edit(appearance => {
        appearance.colors.accent = color;
    });
    const presets = new Gtk.FlowBox({ selection_mode: Gtk.SelectionMode.NONE, max_children_per_line: 9, column_spacing: 6, row_spacing: 6, margin_top: 6, margin_bottom: 6 });
    for (const [name, color] of Object.entries(GNOME_ACCENTS)) {
        const button = new Gtk.Button({ child: swatch(color, 28), tooltip_text: name[0]!.toUpperCase() + name.slice(1), css_classes: ['flat', 'circular'] });
        button.connect('clicked', () => {
            choose(color);
            refresh();
        });
        presets.append(button);
    }
    group.add(presets);
    const custom = new Adw.ActionRow({ title: _('Any color'), subtitle: _('GNOME Shell uses the nearest of its own') });
    let picker = colorButton(context.draft.appearance.colors.accent, choose);
    custom.add_suffix(picker);
    group.add(custom);
    page.add(group);
    const refresh = () => {
        custom.remove(picker);
        picker = colorButton(context.draft.appearance.colors.accent, choose);
        custom.add_suffix(picker);
    };
    context.draft.connect('replaced', refresh);
    return page;
}
