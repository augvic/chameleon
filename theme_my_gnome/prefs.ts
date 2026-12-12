import type Adw from 'gi://Adw';

import { ExtensionPreferences } from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

import { compose } from './composition/index.js';
import { Logger } from './logger/index.js';
import { fillWindow } from './preferences_window/index.js';
import { LANGUAGE_KEY, useLanguage } from './translation/index.js';

/** Composition root of the preferences runtime (a separate GTK process). */
export default class ThemeMyGnomePreferences extends ExtensionPreferences {
    override async fillPreferencesWindow(window: Adw.PreferencesWindow): Promise<void> {
        const logger = new Logger('theme-my-gnome-prefs');
        const settings = this.getSettings();
        useLanguage(`${this.path}/locale`, settings.get_string(LANGUAGE_KEY));
        fillWindow(window, compose(this.path, settings, logger), logger, this.path);
    }
}
