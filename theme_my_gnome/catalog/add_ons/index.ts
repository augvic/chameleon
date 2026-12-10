import type { ExtensionSettingsStore, PackageInstaller } from '../../environment/index.js';
import type { AddOn } from '../../models/index.js';
import { N_ } from '../../translation/index.js';
import type { GtkThemes } from '../gtk_themes/index.js';

export const TILING_MY_GNOME = 'tiling-my-gnome@augvic';
export const TILING_MY_GNOME_RELEASE = `https://github.com/augvic/tiling-my-gnome/releases/latest/download/${TILING_MY_GNOME}.shell-extension.zip`;

/**
 * The add-ons missing that Theme My GNOME could do more with and can install: only those that matter and that the
 * distribution can provide. Blur, the Shell's colors and Qt apps (its own Qt library) need none.
 */
export class AddOns {
    constructor(
        private readonly packageInstaller: PackageInstaller,
        private readonly gtkThemes: GtkThemes,
        private readonly tilingSettings: ExtensionSettingsStore,
    ) {}

    missing(): AddOn[] {
        const candidates: [AddOn, boolean][] = [
            [{ key: 'adw-gtk3', name: 'adw-gtk3', description: N_('Color schemes on GTK 3 apps, changing their look while they are open'), kind: 'package' }, this.gtkThemes.find('adw-gtk3') === null],
            [{ key: TILING_MY_GNOME, name: 'Tiling My GNOME', description: N_('Window border colors'), kind: 'release' }, !this.tilingSettings.isAvailable()],
        ];
        return candidates.filter(([addOn, absent]) => absent && (addOn.kind !== 'package' || this.packageInstaller.canInstall(addOn.key))).map(([addOn]) => addOn);
    }
}
