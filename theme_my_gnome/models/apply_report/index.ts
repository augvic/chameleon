/** How applying went for one target. */
export class BackendResult {
    constructor(readonly target: string, readonly label: string, readonly succeeded: boolean, readonly message = '') {}
}

/** How applying a look went, target by target, and the backup taken before. */
export class ApplyReport {
    readonly results: BackendResult[] = [];
    backupIdentifier = '';

    get failures(): BackendResult[] {
        return this.results.filter(result => !result.succeeded);
    }
}
