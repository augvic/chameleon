import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';

interface ActorNodeConstructor {
    ActorNode: { new: (actor: Clutter.Actor, opacity: number) => Clutter.PaintNode };
}
const ClutterNew = Clutter as unknown as ActorNodeConstructor;
const NAME = 'theme-my-gnome-blur-dim';

/**
 * Darkens a blurred surface as a brightness effect would, drawn straight to the screen: a black layer over it, as
 * dark as the brightness takes away. Put after its blurs, it lays the layer over the surface and what is on it; the
 * corners outside the surface's curve are put back over it.
 */
const SurfaceDimEffect = GObject.registerClass(
class SurfaceDimEffect extends Clutter.Effect {
    darkness = 0;

    override vfunc_paint_node(node: Clutter.PaintNode, _paintContext: Clutter.PaintContext, _flags: Clutter.EffectPaintFlags): void {
        const actor = this.get_actor();
        if (actor === null)
            return;
        node.add_child(ClutterNew.ActorNode.new(actor, -1));
        const alpha = Math.round(this.darkness * actor.get_paint_opacity());
        if (alpha <= 0)
            return;
        const layer = Clutter.ColorNode.new(new Cogl.Color({ red: 0, green: 0, blue: 0, alpha }));
        const [width, height] = actor.get_size();
        layer.add_rectangle(new Clutter.ActorBox({ x1: 0, y1: 0, x2: width, y2: height }));
        node.add_child(layer);
    }
});
type SurfaceDimEffect = InstanceType<typeof SurfaceDimEffect>;

interface Mirror {
    readonly signals: number[];
    readonly surfaces: Set<Clutter.Actor>;
}

/**
 * Dims blurred surfaces without losing their blur. GNOME dims its quick settings behind an open submenu (the power
 * menu, Wi-Fi, sound outputs...) with a brightness effect, and so do extensions that rebuild them (libpanel's quick
 * settings panels): it draws what it darkens off screen first, where a background blur sees nothing behind it. A
 * brightness effect on a blurred surface or on what holds it is kept off, and the surfaces under it darken with its
 * brightness, as it is animated, through a layer of their own.
 */
export class SurfaceDim {
    private readonly mirrors = new Map<Clutter.BrightnessContrastEffect, Mirror>();

    /** Takes over the brightness effects on the surface and on what holds it, up to (not including) the top. */
    follow(surface: Clutter.Actor, top: Clutter.Actor): void {
        for (let current: Clutter.Actor | null = surface; current !== null && current !== top; current = current.get_parent()) {
            for (const effect of current.get_effects()) {
                if (effect instanceof Clutter.BrightnessContrastEffect)
                    this.mirror(effect, surface);
            }
        }
    }

    disable(): void {
        for (const [effect, mirror] of this.mirrors) {
            for (const id of mirror.signals)
                effect.disconnect(id);
            for (const surface of mirror.surfaces)
                surface.remove_effect_by_name(NAME);
            // Left dimmed, it comes back on as its owner would have left it.
            effect.enabled = this.darkness(effect) > 0;
        }
        this.mirrors.clear();
    }

    private mirror(effect: Clutter.BrightnessContrastEffect, surface: Clutter.Actor): void {
        let mirror = this.mirrors.get(effect);
        if (mirror === undefined) {
            const signals = [
                effect.connect('notify::enabled', () => {
                    if (effect.enabled)
                        effect.enabled = false;
                }),
                effect.connect('notify::brightness', () => this.sync(effect)),
            ];
            mirror = { signals, surfaces: new Set() };
            this.mirrors.set(effect, mirror);
            effect.enabled = false;
        }
        if (!mirror.surfaces.has(surface)) {
            mirror.surfaces.add(surface);
            surface.add_effect_with_name(NAME, new SurfaceDimEffect());
            surface.connect('destroy', () => mirror.surfaces.delete(surface));
        }
        this.sync(effect);
    }

    /** How much of the brightness the effect takes away, from 0 to 1. */
    private darkness(effect: Clutter.BrightnessContrastEffect): number {
        const [red, green, blue] = effect.get_brightness();
        return Math.max(0, -Math.min(red, green, blue));
    }

    private sync(effect: Clutter.BrightnessContrastEffect): void {
        const darkness = this.darkness(effect);
        for (const surface of this.mirrors.get(effect)?.surfaces ?? []) {
            const dim = surface.get_effect(NAME) as SurfaceDimEffect | null;
            if (dim !== null && dim.darkness !== darkness) {
                dim.darkness = darkness;
                surface.queue_redraw();
            }
        }
    }
}
