import type { Appearance, Appearances } from '../../models/index.js';

type Listener = () => void;

/**
 * The look being edited, apart from what the system wears: pages change it freely, and it reaches the desktop only
 * when applied. It remembers what was applied last, so the window can tell whether there is anything to apply.
 */
export class Draft {
    private current: Appearance;
    private applied: Appearance;
    private readonly listeners: { changed: Listener[]; replaced: Listener[] } = { changed: [], replaced: [] };

    constructor(private readonly appearances: Appearances, initial: Appearance) {
        this.current = appearances.copy(initial);
        this.applied = appearances.copy(initial);
    }

    get appearance(): Appearance {
        return this.current;
    }

    get pending(): boolean {
        return !this.appearances.equal(this.current, this.applied);
    }

    /** Changes the look with a function that edits it in place. */
    edit(change: (appearance: Appearance) => void): void {
        change(this.current);
        this.emit('changed');
    }

    /** A whole new look to edit (a profile loaded, the system read again); applied says the system wears it already. */
    replace(appearance: Appearance, applied = false): void {
        this.current = this.appearances.copy(appearance);
        if (applied)
            this.applied = this.appearances.copy(appearance);
        this.emit('replaced');
        this.emit('changed');
    }

    markApplied(): void {
        this.applied = this.appearances.copy(this.current);
        this.emit('changed');
    }

    /** Forgets every listener: the pages they belong to are being built again. */
    disconnectAll(): void {
        this.listeners.changed.length = 0;
        this.listeners.replaced.length = 0;
    }

    connect(signal: 'changed' | 'replaced', listener: Listener): void {
        this.listeners[signal].push(listener);
    }

    private emit(signal: 'changed' | 'replaced'): void {
        for (const listener of this.listeners[signal])
            listener();
    }
}
