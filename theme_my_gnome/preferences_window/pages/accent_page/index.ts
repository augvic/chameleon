import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import { colorPicker } from '../../color_picker/index.js';
import { GNOME_ACCENTS } from '../../../palette/index.js';
import { draftPage, swatch } from '../../page_kit/index.js';
import type { PageContext } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** The accent color: GNOME's own, or any color from the editor, which is open from the start; folders take it too. */
export function accentPage(context: PageContext): Adw.PreferencesPage {
    const page = draftPage(context, _('Accent Color'), 'theme-my-gnome-accent-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Accent Color'), description: _('Buttons, selections and folder icons take it, in GTK and Qt apps. GNOME Shell uses the nearest of its own.') });
    const choose = (color: string) => context.draft.edit(appearance => {
        appearance.colors.accent = color;
    });
    const picker = colorPicker.inline(context.draft.appearance.colors.accent, _('Any color'), choose);
    const presets = new Gtk.FlowBox({ selection_mode: Gtk.SelectionMode.NONE, max_children_per_line: 9, column_spacing: 6, row_spacing: 6, margin_top: 6, margin_bottom: 6 });
    for (const [name, color] of Object.entries(GNOME_ACCENTS)) {
        const button = new Gtk.Button({ child: swatch(color, 28), tooltip_text: name[0]!.toUpperCase() + name.slice(1), css_classes: ['flat', 'circular'] });
        button.connect('clicked', () => {
            choose(color);
            picker.set(color);
        });
        presets.append(button);
    }
    group.add(presets);
    picker.content.halign = Gtk.Align.CENTER;
    group.add(picker.content);
    page.add(group);
    context.draft.connect('replaced', () => picker.set(context.draft.appearance.colors.accent));
    return page;
}
