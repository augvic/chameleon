import type { FileSystem } from '../../environment/index.js';
import type { ProfileEntry } from '../../models/index.js';

export class DeleteProfile {
    constructor(private readonly fileSystem: FileSystem) {}

    execute(profile: ProfileEntry): void {
        if (this.fileSystem.isFile(profile.path))
            this.fileSystem.removeTree(profile.path);
    }
}
