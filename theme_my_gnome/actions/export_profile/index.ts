import type { FileSystem } from '../../environment/index.js';
import type { Appearance } from '../../models/index.js';
import type { AppearanceCodec } from '../../serialization/index.js';

export class ExportProfile {
    constructor(private readonly codec: AppearanceCodec, private readonly fileSystem: FileSystem) {}

    execute(appearance: Appearance, destination: string): string {
        const file = destination.slice(destination.lastIndexOf('/') + 1);
        const dot = file.lastIndexOf('.');
        const target = dot > 0 && file.slice(dot) === '.json' ? destination : `${dot > 0 ? destination.slice(0, destination.length - (file.length - dot)) : destination}.json`;
        this.fileSystem.writeText(target, this.codec.dumps(appearance));
        return target;
    }
}
