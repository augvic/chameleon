/** What a program said and how it ended. */
export class CommandResult {
    constructor(readonly exitCode: number, readonly stdout: string, readonly stderr: string) {}

    get succeeded(): boolean {
        return this.exitCode === 0;
    }
}
