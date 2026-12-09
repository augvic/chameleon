/** An error whose message is safe to show to the user as it is. */
export class SafeError extends Error {
    constructor(message: string) {
        super(message);
        this.name = 'SafeError';
    }
}
