import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';

const PREFIX = 'theme-my-gnome-blur';
const FADE = `${PREFIX}-fade`;

interface ActorNodeConstructor {
    ActorNode: { new: (actor: Clutter.Actor, opacity: number) => Clutter.PaintNode };
}
const ClutterNew = Clutter as unknown as ActorNodeConstructor;

function layers(actor: Clutter.Actor): Shell.BlurEffect[] {
    return actor.get_effects().filter((effect): effect is Shell.BlurEffect =>
        effect instanceof Shell.BlurEffect && (effect.get_name() ?? '').startsWith(PREFIX));
}

/**
 * Fades a background blur with its surface. GNOME Shell draws a background blur at full strength whatever the
 * surface's opacity, so a dock or menu fading in shows its whole blur from the first frame and one fading out leaves
 * it behind until the end. Put before the blurs, it sets their radii from the surface's opacity as it is drawn, the
 * blur growing as the surface appears and shrinking as it goes.
 */
const BlurFade = GObject.registerClass(
class BlurFade extends Clutter.Effect {
    radii: readonly number[] = [];

    override vfunc_paint_node(node: Clutter.PaintNode, _paintContext: Clutter.PaintContext, _flags: Clutter.EffectPaintFlags): void {
        const actor = this.get_actor();
        if (actor === null)
            return;
        const strength = actor.get_paint_opacity() / 255;
        layers(actor).forEach((effect, index) => {
            const radius = Math.round((this.radii[index] ?? 0) * strength);
            if (effect.get_radius() !== radius)
                effect.set_radius(radius);
        });
        node.add_child(ClutterNew.ActorNode.new(actor, -1));
    }
});

/**
 * Blurs an actor with a cascade of blurs (ShellBlurStyle.cascade), one effect for each radius, the smallest applied
 * first. A background blur blurs what is already on screen when it is drawn, so each effect, drawn after the one
 * before, blurs that one's result, and fades with the actor (BlurFade); an actor blur draws its actor through its
 * effects from the last to the first.
 */
export function setBlur(actor: Clutter.Actor, radii: readonly number[], mode: Shell.BlurMode): void {
    const ordered = mode === Shell.BlurMode.BACKGROUND ? radii : [...radii].reverse();
    const current = layers(actor);
    const fade = actor.get_effect(FADE) as InstanceType<typeof BlurFade> | null;
    const fading = mode === Shell.BlurMode.BACKGROUND;
    if (current.length === ordered.length && current.every(effect => effect.get_mode() === mode) && (fade !== null) === fading) {
        if (fade !== null)
            fade.radii = ordered;
        current.forEach((effect, index) => effect.set_radius(ordered[index]!));
        return;
    }
    clearBlur(actor);
    if (fading) {
        const effect = new BlurFade();
        effect.radii = ordered;
        actor.add_effect_with_name(FADE, effect);
    }
    ordered.forEach((radius, index) =>
        actor.add_effect_with_name(`${PREFIX}-${index}`, new Shell.BlurEffect({ mode, radius, brightness: 1 })));
}

export function clearBlur(actor: Clutter.Actor): void {
    for (const effect of layers(actor))
        actor.remove_effect(effect);
    actor.remove_effect_by_name(FADE);
}
