import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, QtThemeBuilder, SettingsStore } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import { CustomScheme } from '../../models/index.js';
import type { Appearance, FontSpec, ToolkitChoices } from '../../models/index.js';
import type { ColorMath, QtPaletteBuilder } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';

/** Adwaita's own colors, for a scheme whose colors cannot be read. */
const FALLBACK = {
    light: new CustomScheme('Adwaita Light', 'adwaita-light', '#fafafb', '#ffffff', '#ebebed', '#1f1f1f'),
    dark: new CustomScheme('Adwaita Dark', 'adwaita-dark', '#222226', '#2e2e32', '#2e2e32', '#ffffff'),
};
const WINDOW_MANAGER = 'org.gnome.desktop.wm.preferences';
/** GNOME's own default: only a close button. */
const DEFAULT_BUTTONS = 'appmenu:close';
/** Buttons, fields and menus are rounded as GNOME's own apps' are. */
const RADIUS = 6;
/** Apps that draw video or 3D in their windows: kept opaque, as they were with Kvantum's translucent themes. */
export const OPAQUE_APPS = [
    'kaffeine', 'kmplayer', 'subtitlecomposer', 'kdenlive', 'vlc', 'smplayer', 'smplayer2', 'avidemux', 'avidemux3_qt5',
    'kamoso', 'qtcreator', 'virtualbox', 'virtualboxvm', 'dragon', 'digikam', 'lyx', 'mpv', 'haruna', 'krita', 'obs',
];

/**
 * Qt apps in the color scheme, through Theme My GNOME's own Qt library: the extension builds it for the Qt versions
 * installed and writes ~/.config/theme-my-gnome/qt.conf, which the library reads, and reads again at once, so open
 * apps change with the look. Flat as GNOME's apps are, and see-through in translucent schemes.
 */
export class QtTheme implements Backend {
    readonly key = 'qt_theme';
    readonly label = 'Qt apps';
    readonly description = "~/.config/theme-my-gnome/qt.conf and Theme My GNOME's Qt library: the scheme's colors, fonts, icons and flat look in Qt apps.";
    readonly path: string;

    constructor(
        configuration: Configuration,
        private readonly builder: QtThemeBuilder,
        private readonly paletteBuilder: QtPaletteBuilder,
        private readonly colorMath: ColorMath,
        private readonly fontFormatter: FontFormatter,
        private readonly fileSystem: FileSystem,
        private readonly gsettings: Pick<SettingsStore, 'getString'>,
    ) {
        this.path = configuration.join(configuration.configHome, 'theme-my-gnome', 'qt.conf');
    }

    isAvailable(): boolean {
        return this.builder.canBuild();
    }

    managedFiles(): string[] {
        return [this.path];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        // Written first: open apps take the look at once, even while the library is being built for a new Qt.
        this.fileSystem.writeText(this.path, this.settings(appearance, toolkits));
        this.builder.ensure();
    }

    settings(appearance: Appearance, toolkits: ToolkitChoices): string {
        const scheme = toolkits.palette ?? FALLBACK[toolkits.qtDark ? 'dark' : 'light'];
        const accent = this.colorMath.normalize(appearance.colors.accent);
        const palette = this.paletteBuilder.schemeGroups(scheme, accent);
        const lines = [
            '# Written by Theme My GNOME, which writes it again whenever it applies a look.',
            '[Palette]',
            `active=${palette.active.join(', ')}`,
            `inactive=${palette.inactive.join(', ')}`,
            `disabled=${palette.disabled.join(', ')}`,
            '',
            '[Look]',
            `dark=${toolkits.qtDark ? 'true' : 'false'}`,
            `accent=${accent}`,
            `opacity=${Math.round(scheme.opacity)}`,
            `radius=${RADIUS}`,
            '',
            '[Fonts]',
            `general=${this.font(appearance.fonts.interface)}`,
            `fixed=${this.font(appearance.fonts.monospace)}`,
            '',
            '[Icons]',
            `theme=${toolkits.qtIconTheme}`,
            '',
            '[Windows]',
            `opaque_apps=${OPAQUE_APPS.join(', ')}`,
            '',
            // The title bar's buttons where GNOME puts its own; quoted, as QSettings would split it at the commas.
            '[Decoration]',
            `buttons="${this.buttonLayout()}"`,
            `window_radius=${appearance.windowBorders.radius}`,
        ];
        return `${lines.join('\n')}\n`;
    }

    buttonLayout(): string {
        const layout = this.gsettings.getString(WINDOW_MANAGER, 'button-layout') ?? '';
        return /^[a-z,:]*$/.test(layout) && layout.includes(':') ? layout : DEFAULT_BUTTONS;
    }

    /**
     * "Family,size": what Qt 5 and Qt 6 both read (Qt 5 refuses Qt 6's longer form). Quoted, as QSettings would split
     * it at the comma; a family's own quotes and backslashes escaped for QSettings.
     */
    font(font: FontSpec): string {
        if (!font.family)
            return '';
        const family = font.family.replaceAll('\\', '\\\\').replaceAll('"', '\\"');
        return `"${family},${this.fontFormatter.sizeText(font.size)}"`;
    }
}
