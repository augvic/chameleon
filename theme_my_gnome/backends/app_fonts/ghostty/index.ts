import type { Configuration } from '../../../configuration/index.js';
import type { ManagedBlock } from '../../../environment/index.js';
import type { FontFormatter } from '../../../formatting/index.js';
import type { FontSpec } from '../../../models/index.js';

/** Ghostty's font, in a marked block of its config (an empty font-family first clears the ones set before). */
export class Ghostty {
    private readonly path: string;

    constructor(configuration: Configuration, private readonly managedBlock: ManagedBlock, private readonly fontFormatter: FontFormatter) {
        this.path = configuration.join(configuration.configHome, 'ghostty', 'config');
    }

    managedFiles(): string[] {
        return [this.path];
    }

    apply(font: FontSpec): void {
        this.managedBlock.write(this.path, `font-family = \nfont-family = ${font.family}\nfont-size = ${this.fontFormatter.sizeText(font.size)}`);
    }
}
