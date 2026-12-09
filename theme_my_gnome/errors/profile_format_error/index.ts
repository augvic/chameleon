import { SafeError } from '../safe_error/index.js';

/** A profile or color scheme file that cannot be read: its message says what is wrong with it. */
export class ProfileFormatError extends SafeError {
    constructor(message: string) {
        super(message);
        this.name = 'ProfileFormatError';
    }
}
