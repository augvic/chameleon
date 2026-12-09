import type { Configuration } from '../../configuration/index.js';
import type { ManagedBlock } from '../../environment/index.js';
import type { FontFormatter } from '../../formatting/index.js';
import type { Appearance } from '../../models/index.js';
import type { Backend } from '../backend/index.js';
import { Foot } from './foot/index.js';
import { Ghostty } from './ghostty/index.js';
import { Kitty } from './kitty/index.js';

/** Fonts for terminals that keep their own font settings. */
export class AppFonts implements Backend {
    readonly key = 'app_fonts';
    readonly label = 'Application fonts';
    readonly description = 'Per-application fonts for terminals that keep their own font settings (kitty, foot, Ghostty).';
    private readonly applications: ReadonlyMap<string, Kitty | Foot | Ghostty>;

    constructor(configuration: Configuration, managedBlock: ManagedBlock, fontFormatter: FontFormatter) {
        this.applications = new Map<string, Kitty | Foot | Ghostty>([
            ['kitty', new Kitty(configuration, managedBlock, fontFormatter)],
            ['foot', new Foot(configuration, managedBlock, fontFormatter)],
            ['ghostty', new Ghostty(configuration, managedBlock, fontFormatter)],
        ]);
    }

    supported(): string[] {
        return [...this.applications.keys()];
    }

    isAvailable(): boolean {
        return true;
    }

    managedFiles(): string[] {
        return [...this.applications.values()].flatMap(application => application.managedFiles());
    }

    snapshotSettings(): Record<string, string> {
        return {};
    }

    restoreSettings(): void {}

    apply(appearance: Appearance): void {
        for (const appFont of appearance.fonts.appFonts)
            this.applications.get(appFont.application)?.apply({ family: appFont.font.family, size: appFont.font.size });
    }
}

export { Foot } from './foot/index.js';
export { Ghostty } from './ghostty/index.js';
export { Kitty } from './kitty/index.js';
