import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniEditor, IniUpdate } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { QtPaletteBuilder } from '../../palette/index.js';
import type { Backend } from '../backend/index.js';

const FILE_CHOOSER = 'org.freedesktop.impl.portal.FileChooser';

/** qt5ct / qt6ct: how Qt applications are themed on GNOME. */
export class QtCt implements Backend {
    readonly key: string;
    readonly label: string;
    readonly description: string;
    private readonly directory: string;

    constructor(
        private readonly version: 5 | 6,
        configuration: Configuration,
        private readonly iniEditor: IniEditor,
        private readonly fontFormatter: FontFormatter,
        private readonly paletteBuilder: QtPaletteBuilder,
        private readonly fileSystem: FileSystem,
    ) {
        this.key = `qt${version}ct`;
        this.label = `Qt ${version} (qt${version}ct)`;
        this.description = `~/.config/qt${version}ct: style, icons, fonts and a palette generated from the color scheme and accent color. Always kept up to date; Qt apps use it when the platform theme is qt${version}ct.`;
        this.directory = configuration.join(configuration.configHome, `qt${version}ct`);
    }

    get configurationFile(): string {
        return `${this.directory}/qt${this.version}ct.conf`;
    }

    get schemeFile(): string {
        return `${this.directory}/colors/ThemeMyGnome.conf`;
    }

    /** Written even when qt5ct/qt6ct is not in use, so switching the platform theme to it later already matches. */
    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [this.configurationFile, this.schemeFile];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance, toolkits: ToolkitChoices): void {
        this.fileSystem.writeText(this.schemeFile, this.paletteBuilder.qtCtScheme(toolkits.qtDark, appearance.colors.accent));
        this.iniEditor.update(this.configurationFile, 'Appearance', this.appearanceValues(appearance, toolkits));
        this.iniEditor.update(this.configurationFile, 'Fonts', this.fontValues(appearance));
    }

    appearanceValues(appearance: Appearance, toolkits: ToolkitChoices): IniUpdate {
        const usesPortal = Boolean(appearance.portals.interfaces[FILE_CHOOSER] || appearance.portals.default);
        return {
            style: toolkits.qtStyle,
            icon_theme: toolkits.qtIconTheme || appearance.icons.theme || null,
            custom_palette: 'true',
            color_scheme_path: this.schemeFile,
            standard_dialogs: usesPortal ? 'xdgdesktopportal' : 'default',
        };
    }

    fontValues(appearance: Appearance): IniUpdate {
        const format = (font: Appearance['fonts']['interface']) => (this.version === 6 ? this.fontFormatter.qt6(font) : this.fontFormatter.qt5(font));
        return { general: `"${format(appearance.fonts.interface)}"`, fixed: `"${format(appearance.fonts.monospace)}"` };
    }
}
