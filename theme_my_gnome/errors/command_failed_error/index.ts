import { SafeError } from '../safe_error/index.js';

/** A program the change needed did not do it; the message says why, for the user. */
export class CommandFailedError extends SafeError {
    constructor(message: string) {
        super(message);
        this.name = 'CommandFailedError';
    }
}
