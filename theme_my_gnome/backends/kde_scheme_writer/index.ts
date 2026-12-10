import GLib from 'gi://GLib';

import type { KdeColorSchemes } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem, IniEditor } from '../../environment/index.js';
import type { CustomScheme } from '../../models/index.js';
import type { ColorMath, CustomSchemeBuilder, Sections } from '../../palette/index.js';
import { ColorSchemeComposer } from './color_scheme_composer/index.js';

export const GENERATED_PREFIX = 'ThemeMyGnome';
/** Generated scheme names this extension and Chameleon used, whose active file a backup still keeps. */
const GENERATED_PREFIXES = [GENERATED_PREFIX, 'Chameleon'];

/**
 * Writes the generated KDE color scheme kdeglobals points at. The file name carries a hash of its contents: KDE
 * ignores a request to apply the scheme that is already active, so a changed scheme must be a differently named one.
 */
export class KdeSchemeWriter {
    readonly composer: ColorSchemeComposer;
    private readonly directory: string;

    constructor(configuration: Configuration, kdeColorSchemes: KdeColorSchemes, private readonly iniEditor: IniEditor, colorMath: ColorMath, private readonly fileSystem: FileSystem, private readonly customSchemeBuilder: CustomSchemeBuilder | null = null) {
        this.directory = configuration.join(configuration.dataHome, 'color-schemes');
        this.composer = new ColorSchemeComposer(kdeColorSchemes, iniEditor, colorMath, fileSystem);
    }

    activeFiles(kdeglobals: string): string[] {
        const name = this.iniEditor.read(kdeglobals)['General']?.['ColorScheme'] ?? '';
        return GENERATED_PREFIXES.some(prefix => name.startsWith(`${prefix}-`)) && !name.includes('/') ? [`${this.directory}/${name}.colors`] : [];
    }

    /** palette is the scheme's own colors, used when the base has no .colors file of its own. */
    write(base: string, accent: string, palette: CustomScheme | null = null): [string, Sections] {
        const sections = this.composer.compose(base, accent, palette !== null && this.customSchemeBuilder !== null ? this.customSchemeBuilder.kdeSections(palette) : null);
        const digest = (GLib.compute_checksum_for_string(GLib.ChecksumType.SHA1, this.composer.render(sections), -1) ?? '').slice(0, 8);
        const name = `${GENERATED_PREFIX}-${digest}`;
        Object.assign(sections['General']!, { Name: name, ColorScheme: name });
        // Apps may still have the previous kdeglobals loaded when another profile is applied.
        const path = `${this.directory}/${name}.colors`;
        const text = this.composer.render(sections);
        if (this.fileSystem.readText(path) !== text)
            this.fileSystem.writeText(path, text);
        return [name, sections];
    }
}

export { BASE_KEY, ColorSchemeComposer, LEGACY_BASE_KEY } from './color_scheme_composer/index.js';
