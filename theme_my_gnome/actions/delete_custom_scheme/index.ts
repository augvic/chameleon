import type { CustomSchemes } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { CustomScheme } from '../../models/index.js';

export class DeleteCustomScheme {
    private readonly kdeDirectory: string;

    constructor(configuration: Configuration, private readonly customSchemes: CustomSchemes, private readonly fileSystem: FileSystem) {
        this.kdeDirectory = configuration.join(configuration.dataHome, 'color-schemes');
    }

    execute(scheme: CustomScheme): void {
        for (const path of [this.customSchemes.path(scheme.slug), `${this.kdeDirectory}/${scheme.kdeName}.colors`])
            if (this.fileSystem.isFile(path))
                this.fileSystem.removeTree(path);
    }
}
