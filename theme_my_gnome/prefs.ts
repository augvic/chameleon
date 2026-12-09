import Adw from 'gi://Adw';

import { ExtensionPreferences } from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

/** Composition root of the preferences runtime (a separate GTK process). */
export default class ThemeMyGnomePreferences extends ExtensionPreferences {
    override async fillPreferencesWindow(window: Adw.PreferencesWindow): Promise<void> {
        const page = new Adw.PreferencesPage({ title: 'Theme My GNOME', icon_name: 'preferences-desktop-theme-symbolic' });
        page.add(new Adw.PreferencesGroup({ title: 'Theme My GNOME', description: 'Being built.' }));
        window.add(page);
    }
}
