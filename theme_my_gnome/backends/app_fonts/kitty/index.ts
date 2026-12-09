import type { Configuration } from '../../../configuration/index.js';
import type { ManagedBlock } from '../../../environment/index.js';
import type { FontFormatter } from '../../../formatting/index.js';
import type { FontSpec } from '../../../models/index.js';

/** kitty's font, in a marked block of kitty.conf. */
export class Kitty {
    private readonly path: string;

    constructor(configuration: Configuration, private readonly managedBlock: ManagedBlock, private readonly fontFormatter: FontFormatter) {
        this.path = configuration.join(configuration.configHome, 'kitty', 'kitty.conf');
    }

    managedFiles(): string[] {
        return [this.path];
    }

    apply(font: FontSpec): void {
        this.managedBlock.write(this.path, `font_family ${font.family}\nfont_size ${this.fontFormatter.sizeText(font.size)}`);
    }
}
