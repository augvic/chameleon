import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { SafeError } from '../../errors/index.js';
import { ProfileEntry } from '../../models/index.js';
import type { Appearance } from '../../models/index.js';
import type { AppearanceCodec } from '../../serialization/index.js';

export class SaveProfile {
    constructor(private readonly configuration: Configuration, private readonly codec: AppearanceCodec, private readonly fileSystem: FileSystem) {}

    execute(appearance: Appearance): ProfileEntry {
        const name = appearance.name.trim();
        if (!name)
            throw new SafeError('Give the profile a name first.');
        const path = `${this.configuration.profilesDirectory}/${this.slug(name)}.json`;
        this.fileSystem.writeText(path, this.codec.dumps(appearance));
        return new ProfileEntry(name, path);
    }

    slug(name: string): string {
        return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'profile';
    }
}
