import type { Backend } from '../../backends/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { BackupNotFoundError } from '../../errors/index.js';
import type { Logger } from '../../logger/index.js';

/** Puts back every file and setting a backup kept; files that did not exist then are removed. */
export class RestoreBackup {
    constructor(
        private readonly configuration: Configuration,
        private readonly backends: readonly Backend[],
        private readonly fileSystem: FileSystem,
        private readonly logger: Logger,
    ) {}

    execute(identifier: string): void {
        const directory = `${this.configuration.backupsDirectory}/${identifier}`;
        const text = this.fileSystem.readText(`${directory}/manifest.json`);
        if (text === null)
            throw new BackupNotFoundError(`Backup '${identifier}' does not exist.`);
        const manifest = JSON.parse(text) as { files?: { path: string; existed: boolean; stored: string }[]; settings?: Record<string, Record<string, string>> };
        for (const record of manifest.files ?? []) {
            if (record.existed === true)
                this.fileSystem.copy(`${directory}/files/${record.stored}`, record.path);
            else if (this.fileSystem.isFile(record.path))
                this.fileSystem.removeTree(record.path);
        }
        const settings = manifest.settings ?? {};
        for (const backend of this.backends) {
            const savedKey = [backend.key, ...backend.legacyKeys ?? []].find(key => key in settings);
            if (savedKey === undefined || !backend.isAvailable())
                continue;
            try {
                backend.restoreSettings(settings[savedKey]!);
            } catch (error) {
                this.logger.error(`Could not restore the settings of ${backend.key}`, error);
            }
        }
    }
}
