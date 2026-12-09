import type { Configuration } from '../../configuration/index.js';
import type { IniEditor } from '../../environment/index.js';
import type { Appearance, ToolkitChoices } from '../../models/index.js';
import type { Backend } from '../backend/index.js';

/** Kvantum's chosen theme, when the Qt colors come from Kvantum. */
export class Kvantum implements Backend {
    readonly key = 'kvantum';
    readonly label = 'Kvantum';
    readonly description = '~/.config/Kvantum/kvantum.kvconfig: the Kvantum theme, when the Qt color scheme comes from Kvantum.';
    private readonly path: string;

    constructor(configuration: Configuration, private readonly iniEditor: IniEditor) {
        this.path = configuration.join(configuration.configHome, 'Kvantum', 'kvantum.kvconfig');
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [this.path];
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(_appearance: Appearance, toolkits: ToolkitChoices): void {
        if (toolkits.kvantumTheme)
            this.iniEditor.update(this.path, 'General', { theme: toolkits.kvantumTheme });
    }
}
