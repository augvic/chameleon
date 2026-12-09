import type { ExtensionSettingsStore, PackageInstaller } from '../../environment/index.js';
import type { AddOn } from '../../models/index.js';
import { N_ } from '../../translation/index.js';
import type { GtkThemes } from '../gtk_themes/index.js';
import type { KvantumThemes } from '../kvantum_themes/index.js';
import type { QtPlatformThemes } from '../qt_platform_themes/index.js';
import type { QtStyles } from '../qt_styles/index.js';

export const TILING_MY_GNOME = 'tiling-my-gnome@augvic';
export const TILING_MY_GNOME_RELEASE = `https://github.com/augvic/tiling-my-gnome/releases/latest/download/${TILING_MY_GNOME}.shell-extension.zip`;

/**
 * The add-ons missing that Theme My GNOME could do more with and can install: only those that matter (a Qt platform
 * theme only when none is installed) and that the distribution can provide. Blur and the Shell's colors need none.
 */
export class AddOns {
    constructor(
        private readonly packageInstaller: PackageInstaller,
        private readonly gtkThemes: GtkThemes,
        private readonly kvantumThemes: KvantumThemes,
        private readonly qtPlatformThemes: QtPlatformThemes,
        private readonly qtStyles: QtStyles,
        private readonly tilingSettings: ExtensionSettingsStore,
    ) {}

    missing(): AddOn[] {
        const candidates: [AddOn, boolean][] = [
            [{ key: 'kvantum', name: 'Kvantum', description: N_('See-through Qt windows in translucent color schemes'), kind: 'package' }, !this.kvantumThemes.styleInstalled()],
            [{ key: 'adw-gtk3', name: 'adw-gtk3', description: N_('Color schemes on GTK 3 apps, changing their look while they are open'), kind: 'package' }, this.gtkThemes.find('adw-gtk3') === null],
            [{ key: 'qt6ct', name: 'qt6ct', description: N_('Color schemes, icons and fonts in Qt apps'), kind: 'package' }, !this.qtPlatformThemes.recommended()],
            [{ key: 'breeze', name: 'Breeze', description: N_("KDE's style for Qt apps in opaque color schemes"), kind: 'package' }, this.qtStyles.preferred() !== 'Breeze'],
            [{ key: TILING_MY_GNOME, name: 'Tiling My GNOME', description: N_('Window border colors'), kind: 'release' }, !this.tilingSettings.isAvailable()],
        ];
        return candidates.filter(([addOn, absent]) => absent && (addOn.kind !== 'package' || this.packageInstaller.canInstall(addOn.key))).map(([addOn]) => addOn);
    }
}
