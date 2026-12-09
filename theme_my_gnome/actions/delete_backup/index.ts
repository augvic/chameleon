import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { BackupNotFoundError, SafeError } from '../../errors/index.js';
import { ORIGINAL_IDENTIFIER } from '../create_backup/index.js';

export class DeleteBackup {
    constructor(private readonly configuration: Configuration, private readonly fileSystem: FileSystem) {}

    execute(identifier: string): void {
        if (identifier === ORIGINAL_IDENTIFIER)
            throw new SafeError('The original configuration backup is kept so you can always go back.');
        const directory = `${this.configuration.backupsDirectory}/${identifier}`;
        if (!this.fileSystem.isFile(`${directory}/manifest.json`))
            throw new BackupNotFoundError(`Backup '${identifier}' does not exist.`);
        this.fileSystem.removeTree(directory);
    }
}
