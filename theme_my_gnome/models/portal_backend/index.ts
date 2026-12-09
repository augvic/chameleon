/** An installed xdg-desktop-portal backend, the interfaces it implements and the desktops it is meant for. */
export class PortalBackend {
    constructor(
        readonly name: string,
        readonly interfaces: readonly string[],
        readonly useIn: readonly string[],
    ) {}
}
