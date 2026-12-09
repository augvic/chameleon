/** The login screen service, and what of the user's appearance it can take. */
export class DisplayManager {
    constructor(
        readonly key: string,
        readonly label: string,
        readonly supportsAppearance: boolean,
        readonly supportsBackground: boolean,
        readonly reason: string,
    ) {}
}
