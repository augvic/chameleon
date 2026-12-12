import GLib from 'gi://GLib';

import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniEditor, IniUpdate, SessionMessages } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { Sections } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';
import { QT_PLATFORM_THEME } from '../../synchronization/index.js';
import type { KdeSchemeWriter } from '../kde_scheme_writer/index.js';

const KDE_PORTAL_SERVICE = 'plasma-xdg-desktop-portal-kde.service';
const AUTOMATIC_LOOK_AND_FEEL = 'AutomaticLookAndFeel';
// KGlobalSettings::ChangeType values.
const PALETTE_CHANGED = 0;
/** The color schemes this extension writes, a new name for each look. */
const OWN_SCHEME_PREFIX = 'ThemeMyGnome-';
const ICON_CHANGED = 4;

/** KDE apps (Dolphin, Kate, Okular…) read kdeglobals on GNOME too, not only inside Plasma. */
export class KdeApplications implements Backend {
    readonly key = 'kde_applications';
    readonly label = 'KDE applications';
    readonly description = '~/.config/kdeglobals plus a generated color scheme: colors, accent, icon theme, widget style and fonts used by Dolphin, Kate and every Qt app on the KDE platform theme.';
    private readonly path: string;
    private readonly iconCache: string;
    private readonly configHome: string;

    constructor(
        configuration: Configuration,
        private readonly iniEditor: IniEditor,
        private readonly fontFormatter: FontFormatter,
        private readonly schemeWriter: KdeSchemeWriter,
        private readonly sessionBus: SessionMessages,
        private readonly fileSystem: FileSystem,
    ) {
        this.path = configuration.join(configuration.configHome, 'kdeglobals');
        this.iconCache = configuration.join(configuration.cacheHome, 'icon-cache.kcache');
        this.configHome = configuration.configHome;
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [this.path, ...this.schemeWriter.activeFiles(this.path), ...this.appSchemeOverrides()];
    }

    /**
     * KDE apps' own settings that name a color scheme keep it over the one kdeglobals names: an empty one (the app's
     * "Default", which outside Plasma is Breeze; Konsole writes it) or one this extension wrote for an earlier look.
     * Without them the app takes kdeglobals' scheme, and follows each new look; a scheme the user chose in an app stays.
     */
    appSchemeOverrides(): string[] {
        return [...this.fileSystem.list(this.configHome)].filter(name => name.endsWith('rc')).sort()
            .map(name => `${this.configHome}/${name}`)
            .filter(path => {
                if (!this.fileSystem.isFile(path))
                    return false;
                const scheme = this.iniEditor.read(path)['UiSettings']?.['ColorScheme'];
                return scheme !== undefined && (scheme.trim() === '' || scheme.startsWith(OWN_SCHEME_PREFIX));
            });
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {
        this.notifyLookAndFeel();
        this.removeIconCache();
        this.notifyRunningApplications();
        this.restartKdeDialogs();
    }

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        const [, scheme] = this.schemeWriter.write(toolkits.kdeColorScheme, appearance.colors.accent, toolkits.palette);
        const sections = this.kdeglobalsSections(scheme);
        this.merge(sections, 'General', this.generalValues(appearance));
        const iconTheme = toolkits.qtIconTheme || appearance.icons.theme;
        if (iconTheme)
            this.merge(sections, 'Icons', { Theme: iconTheme });
        const kde = this.iniEditor.read(this.path)['KDE'] ?? {};
        const automaticLookAndFeel = ['true', 'on', 'yes', '1'].includes((kde[AUTOMATIC_LOOK_AND_FEEL] ?? '').toLowerCase());
        const settings: IniUpdate = { widgetStyle: toolkits.qtStyle };
        if (automaticLookAndFeel)
            // KDED also starts on GNOME and can replace the profile with its scheduled global theme.
            settings[AUTOMATIC_LOOK_AND_FEEL] = 'false';
        this.merge(sections, 'KDE', settings);
        this.merge(sections, 'WM', { activeFont: this.fontFormatter.qt6(appearance.fonts.windowTitle) });
        // Outside Plasma, KDE apps pick Breeze's light or dark scheme themselves, blue accent and all, unless their
        // settings name a scheme: kdeglobals names this one for all of them.
        this.merge(sections, 'UiSettings', { ColorScheme: scheme['General']?.['ColorScheme'] ?? null });
        this.iniEditor.updateSections(this.path, sections);
        for (const path of this.appSchemeOverrides())
            this.iniEditor.update(path, 'UiSettings', { ColorScheme: null });
        if (automaticLookAndFeel)
            this.notifyLookAndFeel();
        this.removeIconCache();
        this.notifyRunningApplications();
        // Theme My GNOME's Qt library changes the KDE portal's look while it runs; restarting it would leave apps
        // that ask for a dialog meanwhile with their own GTK one.
        if (toolkits.qtPlatformTheme !== QT_PLATFORM_THEME)
            this.restartKdeDialogs();
    }

    /**
     * On GNOME nothing else tells open KDE apps that kdeglobals changed, so they keep the old look, or mix it with
     * the new one. Icons are recolored with the palette the app had when they reload, which lags one step behind on
     * the first round: the second round brings palette and icons in line.
     */
    notifyRunningApplications(): void {
        for (let round = 0; round < 2; round++) {
            for (const change of [PALETTE_CHANGED, ICON_CHANGED])
                this.sessionBus.emitSignal('/KGlobalSettings', 'org.kde.KGlobalSettings', 'notifyChange', new GLib.Variant('(ii)', [change, 0]));
            this.sessionBus.emitSignal('/KIconLoader', 'org.kde.KIconLoader', 'iconChanged', new GLib.Variant('(i)', [0]));
        }
    }

    /** KConfigWatcher expects the changed keys as byte arrays and reloads kdeglobals on this signal. */
    notifyLookAndFeel(): void {
        const key = new TextEncoder().encode(AUTOMATIC_LOOK_AND_FEEL);
        this.sessionBus.emitSignal('/kdeglobals', 'org.kde.kconfig.notify', 'ConfigChanged', new GLib.Variant('(a{saay})', [{ KDE: [key] }]));
    }

    /**
     * On GNOME nothing tells running KDE processes that the scheme changed, and the KDE portal that draws file
     * dialogs lives for the whole session; restarting it makes the next dialog use the new colors.
     */
    restartKdeDialogs(): void {
        this.sessionBus.tryRestartUnit(KDE_PORTAL_SERVICE);
    }

    removeIconCache(): void {
        if (this.fileSystem.exists(this.iconCache))
            this.fileSystem.removeTree(this.iconCache);
    }

    /**
     * Older readers still take colors from kdeglobals, so the groups are mirrored there; the stale hash would make KDE
     * tools think the scheme changed behind their back.
     */
    kdeglobalsSections(scheme: Sections): Record<string, IniUpdate> {
        const sections: Record<string, IniUpdate> = {};
        for (const [section, values] of Object.entries(scheme))
            if (['Colors:', 'ColorEffects:', 'WM'].some(prefix => section.startsWith(prefix)))
                sections[section] = { ...values };
        const general = scheme['General'] ?? {};
        sections['General'] = {
            ColorScheme: general['ColorScheme'] ?? null,
            AccentColor: general['AccentColor'] ?? null,
            LastUsedCustomAccentColor: general['LastUsedCustomAccentColor'] ?? null,
            ColorSchemeHash: null,
        };
        return sections;
    }

    generalValues(appearance: Appearance): IniUpdate {
        const fonts = appearance.fonts;
        const interfaceFont = this.fontFormatter.qt6(fonts.interface);
        return {
            font: interfaceFont,
            menuFont: interfaceFont,
            toolBarFont: interfaceFont,
            fixed: this.fontFormatter.qt6(fonts.monospace),
            XftAntialias: fonts.antialiasing === 'none' ? 'false' : 'true',
            XftHintStyle: this.fontFormatter.hintStyle(fonts.hinting),
            XftSubPixel: this.fontFormatter.xftRgba(fonts.antialiasing),
        };
    }

    merge(sections: Record<string, IniUpdate>, section: string, values: IniUpdate): void {
        sections[section] = { ...(sections[section] ?? {}), ...values };
    }
}
