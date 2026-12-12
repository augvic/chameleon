import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

import type { PageContext } from '../../page_kit/index.js';
import { DEFAULT_DOCK_RADIUS, MAX_DOCK_RADIUS } from '../../../models/index.js';
import { choiceRow, draftPage, showChoice } from '../../page_kit/index.js';
import { _ } from '../../../translation/index.js';

/** App-grid sorting and Theme My GNOME's native, persistent GNOME Shell dock. */
export function applicationsPage(context: PageContext): Adw.PreferencesPage {
    const page = draftPage(context, _('Applications'), 'theme-my-gnome-applications-symbolic');
    const group = new Adw.PreferencesGroup({ title: _('Applications'), description: _('Choose how GNOME shows your apps.') });
    const alphabetical = new Adw.SwitchRow({
        title: _('Menu in alphabetical order'),
        subtitle: _('Sort the app grid alphabetically and keep your previous arrangement to restore later.'),
        active: context.draft.appearance.applications.alphabeticalMenu,
    });
    alphabetical.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.alphabeticalMenu = alphabetical.active;
    }));
    const startInOverview = new Adw.SwitchRow({
        title: _('Start the session in the overview'),
        subtitle: _('Open the overview as you log in, as GNOME does. Off, the desktop shows first.'),
        active: context.draft.appearance.applications.startInOverview,
    });
    startInOverview.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.startInOverview = startInOverview.active;
    }));
    const dock = new Adw.SwitchRow({
        title: _('Dash to Dock'),
        subtitle: _('Keep a dock with favorite and running apps visible on the desktop.'),
        active: context.draft.appearance.applications.dashToDock,
    });
    dock.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.dashToDock = dock.active;
    }));
    const position = choiceRow(_('Dock position'), [['left', _('Left')], ['right', _('Right')], ['bottom', _('Bottom')]],
        context.draft.appearance.applications.dockPosition, value => context.draft.edit(appearance => {
            appearance.applications.dockPosition = value as typeof appearance.applications.dockPosition;
        }));
    const autoHide = new Adw.SwitchRow({
        title: _('Auto-hide'),
        subtitle: _('Reveal the dock when the pointer reaches the screen edge.'),
        active: context.draft.appearance.applications.dockAutoHide,
    });
    autoHide.connect('notify::active', () => context.draft.edit(appearance => {
        appearance.applications.dockAutoHide = autoHide.active;
    }));
    const iconSize = new Adw.SpinRow({
        title: _('Icon size'),
        adjustment: new Gtk.Adjustment({ lower: 24, upper: 64, step_increment: 2, page_increment: 8, value: context.draft.appearance.applications.dockIconSize }),
        digits: 0,
    });
    iconSize.connect('notify::value', () => context.draft.edit(appearance => {
        appearance.applications.dockIconSize = Math.round(iconSize.value);
    }));
    const cornerRadius = new Adw.SpinRow({
        title: _('Dock corner radius'),
        subtitle: _('Set 0 for square corners.'),
        adjustment: new Gtk.Adjustment({ lower: 0, upper: MAX_DOCK_RADIUS, step_increment: 1, page_increment: 4, value: context.draft.appearance.applications.dockRadius ?? DEFAULT_DOCK_RADIUS }),
        digits: 0,
    });
    cornerRadius.connect('notify::value', () => context.draft.edit(appearance => {
        appearance.applications.dockRadius = Math.round(cornerRadius.value);
    }));
    const setSensitivity = () => {
        position.sensitive = dock.active;
        autoHide.sensitive = dock.active;
        iconSize.sensitive = dock.active;
        cornerRadius.sensitive = dock.active;
    };
    dock.connect('notify::active', setSensitivity);
    group.add(alphabetical);
    group.add(startInOverview);
    group.add(dock);
    group.add(position);
    group.add(autoHide);
    group.add(iconSize);
    group.add(cornerRadius);
    page.add(group);
    context.draft.connect('changed', () => {
        alphabetical.active = context.draft.appearance.applications.alphabeticalMenu;
        startInOverview.active = context.draft.appearance.applications.startInOverview;
        dock.active = context.draft.appearance.applications.dashToDock;
        showChoice(position, context.draft.appearance.applications.dockPosition);
        autoHide.active = context.draft.appearance.applications.dockAutoHide;
        iconSize.value = context.draft.appearance.applications.dockIconSize;
        cornerRadius.value = context.draft.appearance.applications.dockRadius ?? DEFAULT_DOCK_RADIUS;
        setSensitivity();
    });
    setSensitivity();
    return page;
}
