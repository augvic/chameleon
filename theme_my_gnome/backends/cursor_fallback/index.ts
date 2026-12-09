import type { Configuration } from '../../configuration/index.js';
import type { IniEditor } from '../../environment/index.js';
import type { Appearance } from '../../models/index.js';
import type { Backend } from '../backend/index.js';

/** The "default" cursor theme, which X11 and XWayland apps fall back on where nothing else is configured. */
export class CursorFallback implements Backend {
    readonly key = 'cursor_fallback';
    readonly label = 'Default cursor (X11/XWayland)';
    readonly description = '~/.icons/default/index.theme, the cursor used where nothing else is configured.';
    private readonly paths: readonly string[];

    constructor(configuration: Configuration, private readonly iniEditor: IniEditor) {
        this.paths = [configuration.join(configuration.home, '.icons', 'default', 'index.theme'), configuration.join(configuration.dataHome, 'icons', 'default', 'index.theme')];
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [...this.paths];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance): void {
        if (!appearance.cursors.theme)
            return;
        for (const path of this.paths)
            this.iniEditor.update(path, 'Icon Theme', { Name: 'Default', Comment: 'Default cursor theme', Inherits: appearance.cursors.theme });
    }
}
