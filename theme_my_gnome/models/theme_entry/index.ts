/** An installed theme folder and what it styles ("gtk-3.0", "icons", "cursors", …). */
export class ThemeEntry {
    constructor(
        readonly name: string,
        readonly path: string,
        readonly capabilities: ReadonlySet<string> = new Set(),
    ) {}

    supports(capability: string): boolean {
        return this.capabilities.has(capability);
    }
}
