import type Gio from 'gi://Gio';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const START_IN_OVERVIEW = 'start-in-overview';

/** What the Shell's session mode and layout show of themselves; private in the typings. */
interface SessionMode {
    hasOverview: boolean;
}
interface StartingLayout {
    _startingUp?: boolean;
    connect(signal: string, callback: () => void): number;
    disconnect(id: number): void;
}

/**
 * Whether the session starts in GNOME's overview. GNOME opens it as its start-up animation, when the session has an
 * overview: unless the user wants it, the session is said to have none while it starts, so the animation shows the
 * desktop instead, and has it again as soon as the start is complete. Extensions are loaded while the session starts,
 * and may come after that animation has begun: the overview it opened then closes as the start completes.
 */
export class StartupOverview {
    private completeId = 0;
    /** The session was told it has no overview while it starts. */
    private restoreOverview = false;

    constructor(private readonly settings: Gio.Settings) {}

    enable(): void {
        const layout = Main.layoutManager as unknown as StartingLayout;
        const mode = Main.sessionMode as unknown as SessionMode;
        if (!layout._startingUp || !mode.hasOverview || this.settings.get_boolean(START_IN_OVERVIEW))
            return;
        if (Main.overview.visible) {
            // Hidden during its own start-up animation, the overview would stay up: it is hidden once that is over.
            this.completeId = layout.connect('startup-complete', () => {
                this.forget();
                Main.overview.hide();
            });
            return;
        }
        mode.hasOverview = false;
        this.restoreOverview = true;
        this.completeId = layout.connect('startup-complete', () => this.restore());
    }

    disable(): void {
        this.restore();
    }

    private restore(): void {
        this.forget();
        if (this.restoreOverview)
            (Main.sessionMode as unknown as SessionMode).hasOverview = true;
        this.restoreOverview = false;
    }

    private forget(): void {
        if (this.completeId === 0)
            return;
        (Main.layoutManager as unknown as StartingLayout).disconnect(this.completeId);
        this.completeId = 0;
    }
}
