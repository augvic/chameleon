import type { FileSystem, Programs } from '../../environment/index.js';

export const QT_PLATFORM_PLUGIN_DIRECTORIES = [
    '/usr/lib/qt6/plugins/platformthemes', '/usr/lib64/qt6/plugins/platformthemes', '/usr/lib/x86_64-linux-gnu/qt6/plugins/platformthemes',
];
const KNOWN: readonly (readonly [string, string, string])[] = [
    ['kde', 'KDE (Plasma integration: kdeglobals colors, icons and dialogs)', 'KDEPlasmaPlatformTheme6'],
    ['qt6ct', 'qt6ct', 'libqt6ct'],
    ['qt5ct', 'qt5ct', 'libqt5ct'],
    ['gtk3', 'GTK 3 (native GTK dialogs)', 'libqgtk3'],
    ['xdgdesktopportal', 'XDG portal', 'libqxdgdesktopportal'],
];

/** Which QT_QPA_PLATFORMTHEME values have a plugin installed on the system. */
export class QtPlatformThemes {
    constructor(
        private readonly fileSystem: FileSystem,
        private readonly programs: Programs,
        private readonly pluginDirectories: readonly string[] = QT_PLATFORM_PLUGIN_DIRECTORIES,
    ) {}

    installed(): Set<string> {
        const plugins = new Set(this.pluginDirectories.flatMap(directory =>
            this.fileSystem.list(directory).filter(file => file.endsWith('.so')).map(file => file.slice(0, -'.so'.length))));
        const found = new Set(KNOWN.filter(([, , plugin]) => plugins.has(plugin)).map(([key]) => key));
        for (const name of ['qt6ct', 'qt5ct'])
            if (this.programs.exists(name))
                found.add(name);
        return found;
    }

    available(): (readonly [string, string])[] {
        const installed = this.installed();
        return [...KNOWN.filter(([key]) => installed.has(key)).map(([key, label]) => [label, key] as const), ['Leave unset (Qt default)', ''] as const];
    }

    recommended(): string {
        const installed = this.installed();
        return ['kde', 'qt6ct', 'qt5ct'].find(key => installed.has(key)) ?? '';
    }
}
