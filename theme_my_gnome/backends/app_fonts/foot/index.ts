import type { Configuration } from '../../../configuration/index.js';
import type { ManagedBlock } from '../../../environment/index.js';
import type { FontFormatter } from '../../../formatting/index.js';
import type { FontSpec } from '../../../models/index.js';

/** foot's font, in a marked block of foot.ini. */
export class Foot {
    private readonly path: string;

    constructor(configuration: Configuration, private readonly managedBlock: ManagedBlock, private readonly fontFormatter: FontFormatter) {
        this.path = configuration.join(configuration.configHome, 'foot', 'foot.ini');
    }

    managedFiles(): string[] {
        return [this.path];
    }

    apply(font: FontSpec): void {
        this.managedBlock.write(this.path, `[main]\nfont=${font.family}:size=${this.fontFormatter.sizeText(font.size)}`);
    }
}
