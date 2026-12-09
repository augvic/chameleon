import { SafeError } from '../safe_error/index.js';

export class BackupNotFoundError extends SafeError {
    constructor(message: string) {
        super(message);
        this.name = 'BackupNotFoundError';
    }
}
