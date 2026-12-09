import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';

import { Logger } from './logger/index.js';

/** Everything `enable()` builds, kept so `disable()` can take it apart in reverse. */
interface Runtime {
    readonly logger: Logger;
}

/**
 * Composition root of the shell runtime: the one place where every component
 * is constructed and wired, in dependency order.
 */
export default class ThemeMyGnomeExtension extends Extension {
    private runtime: Runtime | null = null;

    override enable(): void {
        const logger = new Logger('theme-my-gnome');
        this.runtime = { logger };
        logger.info('enabled');
    }

    override disable(): void {
        this.runtime?.logger.info('disabled');
        this.runtime = null;
    }
}
