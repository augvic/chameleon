import type Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';

const PREFIX = 'theme-my-gnome-blur';

function layers(actor: Clutter.Actor): Shell.BlurEffect[] {
    return actor.get_effects().filter((effect): effect is Shell.BlurEffect =>
        effect instanceof Shell.BlurEffect && (effect.get_name() ?? '').startsWith(PREFIX));
}

/**
 * Blurs an actor with a cascade of blurs (ShellBlurStyle.cascade), one effect for each radius, the smallest applied
 * first. A background blur blurs what is already on screen when it is drawn, so each effect, drawn after the one
 * before, blurs that one's result; an actor blur draws its actor through its effects from the last to the first.
 */
export function setBlur(actor: Clutter.Actor, radii: readonly number[], mode: Shell.BlurMode): void {
    const ordered = mode === Shell.BlurMode.BACKGROUND ? radii : [...radii].reverse();
    const current = layers(actor);
    if (current.length === ordered.length && current.every(effect => effect.get_mode() === mode)) {
        current.forEach((effect, index) => effect.set_radius(ordered[index]!));
        return;
    }
    clearBlur(actor);
    ordered.forEach((radius, index) =>
        actor.add_effect_with_name(`${PREFIX}-${index}`, new Shell.BlurEffect({ mode, radius, brightness: 1 })));
}

export function clearBlur(actor: Clutter.Actor): void {
    for (const effect of layers(actor))
        actor.remove_effect(effect);
}
