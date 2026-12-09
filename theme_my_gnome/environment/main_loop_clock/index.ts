import GLib from 'gi://GLib';

import type { Clock } from '../app_processes/index.js';

/** Time on GLib's main loop: waiting never blocks GNOME Shell. */
export class MainLoopClock implements Clock {
    private readonly sources = new Set<number>();

    now(): number {
        return GLib.get_monotonic_time() / 1000;
    }

    sleep(milliseconds: number): Promise<void> {
        return new Promise(resolve => {
            const source = GLib.timeout_add(GLib.PRIORITY_DEFAULT, Math.max(0, Math.round(milliseconds)), () => {
                this.sources.delete(source);
                resolve();
                return GLib.SOURCE_REMOVE;
            });
            this.sources.add(source);
        });
    }

    /** Drops every pending wait: the work waiting on them is abandoned along with the extension. */
    cancelAll(): void {
        for (const source of this.sources)
            GLib.source_remove(source);
        this.sources.clear();
    }
}
