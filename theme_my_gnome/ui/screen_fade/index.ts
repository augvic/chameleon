import Clutter from 'gi://Clutter';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

/**
 * A black layer over the whole screen, the top bar and every window included, so a new look is applied unseen: panels
 * and apps reload behind it, and it fades away once everything has settled.
 */
export class ScreenFade {
    private veil: St.Widget | null = null;

    down(milliseconds: number): Promise<void> {
        const veil = this.ensure();
        return this.ease(veil, 255, milliseconds);
    }

    async up(milliseconds: number): Promise<void> {
        if (this.veil === null)
            return;
        await this.ease(this.veil, 0, milliseconds);
        this.destroy();
    }

    destroy(): void {
        this.veil?.destroy();
        this.veil = null;
    }

    private ensure(): St.Widget {
        if (this.veil !== null)
            return this.veil;
        const veil = new St.Widget({ style: 'background-color: black;', opacity: 0, reactive: true });
        veil.add_constraint(new Clutter.BindConstraint({ source: global.stage, coordinate: Clutter.BindCoordinate.ALL }));
        Main.uiGroup.add_child(veil);
        Main.uiGroup.set_child_above_sibling(veil, null);
        this.veil = veil;
        return veil;
    }

    private ease(veil: St.Widget, opacity: number, milliseconds: number): Promise<void> {
        return new Promise(resolve => {
            veil.remove_all_transitions();
            veil.ease({ opacity, duration: milliseconds, mode: Clutter.AnimationMode.EASE_IN_OUT_CUBIC, onStopped: () => resolve() });
        });
    }
}
