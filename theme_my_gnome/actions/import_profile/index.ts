import type { FileSystem } from '../../environment/index.js';
import { SafeError } from '../../errors/index.js';
import type { ProfileEntry } from '../../models/index.js';
import type { AppearanceCodec } from '../../serialization/index.js';
import type { SaveProfile } from '../save_profile/index.js';

/** Takes a profile file in as a saved profile, named after the file when it has no name of its own. */
export class ImportProfile {
    constructor(private readonly codec: AppearanceCodec, private readonly saveProfile: SaveProfile, private readonly fileSystem: FileSystem) {}

    execute(source: string): ProfileEntry {
        const file = source.slice(source.lastIndexOf('/') + 1);
        const text = this.fileSystem.readText(source);
        if (text === null)
            throw new SafeError(`Could not read ${file}.`);
        const appearance = this.codec.loads(text);
        if (!appearance.name.trim() || appearance.name === 'Untitled')
            appearance.name = file.includes('.') ? file.slice(0, file.lastIndexOf('.')) : file;
        return this.saveProfile.execute(appearance);
    }
}
