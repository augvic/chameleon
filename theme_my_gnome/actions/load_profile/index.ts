import type { FileSystem } from '../../environment/index.js';
import { SafeError } from '../../errors/index.js';
import type { Appearance, ProfileEntry } from '../../models/index.js';
import type { AppearanceCodec } from '../../serialization/index.js';

export class LoadProfile {
    constructor(private readonly codec: AppearanceCodec, private readonly fileSystem: FileSystem) {}

    execute(profile: ProfileEntry): Appearance {
        const text = this.fileSystem.readText(profile.path);
        if (text === null)
            throw new SafeError(`Could not read the profile ${profile.name}.`);
        return this.codec.loads(text);
    }
}
