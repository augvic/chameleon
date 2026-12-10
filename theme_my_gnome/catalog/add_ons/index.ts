import type { ExtensionSettingsStore, PackageInstaller, QtThemeBuilder } from '../../environment/index.js';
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
        private readonly qtThemeBuilder: Pick<QtThemeBuilder, 'versions'>,
    ) {}

    missing(): AddOn[] {
        const candidates: [AddOn, boolean][] = [
            [{ key: 'fontconfig', name: N_('Fontconfig'), description: N_('Font cache and font selection on the login screen'), kind: 'package' }, !this.packageInstaller.hasProgram('fc-cache') || !this.packageInstaller.hasProgram('fc-list')],
            [{ key: 'gtk-update-icon-cache', name: N_('GTK icon cache utility'), description: N_('Refresh custom icon themes so GTK apps can find them'), kind: 'package' }, !this.packageInstaller.hasProgram('gtk-update-icon-cache')],
            [{ key: 'cmake', name: N_('CMake'), description: N_('Build Theme My GNOME’s Qt support for installed Qt apps'), kind: 'package' }, this.qtThemeBuilder.versions().size > 0 && !this.packageInstaller.hasProgram('cmake')],
            [{ key: 'cxx-compiler', name: N_('C++ compiler'), description: N_('Build Theme My GNOME’s Qt support for installed Qt apps'), kind: 'package' }, this.qtThemeBuilder.versions().size > 0 && !this.packageInstaller.hasProgram('c++')],
            [{ key: 'adw-gtk3', name: 'adw-gtk3', description: N_('Color schemes on GTK 3 apps, changing their look while they are open'), kind: 'package' }, this.gtkThemes.find('adw-gtk3') === null],
            [{ key: TILING_MY_GNOME, name: 'Tiling My GNOME', description: N_('Window border colors'), kind: 'release' }, !this.tilingSettings.isAvailable()],
        ];
        return candidates.filter(([addOn, absent]) => absent && (addOn.kind !== 'package' || this.packageInstaller.canInstall(addOn.key))).map(([addOn]) => addOn);
    }
}
