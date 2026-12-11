import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Mtk from 'gi://Mtk';
import Shell from 'gi://Shell';

const PREFIX = 'theme-my-gnome-blur';
const SAVE = `${PREFIX}-fade`;
const MIX = `${PREFIX}-fade-mix`;

/** Constructors the GObject introspection data has, and the typings leave out. */
interface ClutterConstructors {
    ActorNode: { new: (actor: Clutter.Actor, opacity: number) => Clutter.PaintNode };
    BlitNode: { new: (source: Cogl.Framebuffer) => Clutter.PaintNode & { add_blit_rectangle(srcX: number, srcY: number, dstX: number, dstY: number, width: number, height: number): void } };
    PipelineNode: { new: (pipeline: Cogl.Pipeline) => Clutter.PaintNode };
}
interface CoglConstructors {
    Pipeline: { new: (context: Cogl.Context) => Cogl.Pipeline };
}
const ClutterNew = Clutter as unknown as ClutterConstructors;
const CoglNew = Cogl as unknown as CoglConstructors;

function layers(actor: Clutter.Actor): Shell.BlurEffect[] {
    return actor.get_effects().filter((effect): effect is Shell.BlurEffect =>
        effect instanceof Shell.BlurEffect && (effect.get_name() ?? '').startsWith(PREFIX));
}

/** What is behind a fading surface, sharp, saved before its blurs draw. */
class Behind {
    private width = 0;
    private height = 0;
    private framebuffer: Cogl.Framebuffer | null = null;
    pipeline: Cogl.Pipeline | null = null;
    /** How much of the sharp desktop to draw back over the blur this frame (0 while fully shown). */
    pending = 0;

    /** Saves what is under the actor on the monitor being drawn; false when there is nothing to save. */
    save(actor: Clutter.Actor, node: Clutter.PaintNode, paintContext: Clutter.PaintContext): boolean {
        const source = paintContext.get_framebuffer();
        // A screenshot draws to none of the monitors, and shows no blur to fade.
        const view = actor.peek_stage_views().find(candidate => candidate.get_framebuffer() === source || candidate.get_onscreen() === source);
        if (view === undefined)
            return false;
        const scale = view.get_scale();
        const layout = new Mtk.Rectangle();
        view.get_layout(layout);
        const extents = actor.get_transformed_extents();
        const width = Math.round(extents.get_width() * scale);
        const height = Math.round(extents.get_height() * scale);
        if (width <= 0 || height <= 0)
            return false;
        this.target(width, height);
        const blit = ClutterNew.BlitNode.new(source);
        blit.add_blit_rectangle(Math.round((extents.get_x() - layout.x) * scale), Math.round((extents.get_y() - layout.y) * scale), 0, 0, width, height);
        const layer = Clutter.LayerNode.new_to_framebuffer(this.framebuffer!, this.pipeline!);
        layer.add_child(blit);
        node.add_child(layer);
        return true;
    }

    private target(width: number, height: number): void {
        if (this.framebuffer !== null && this.width === width && this.height === height)
            return;
        const context = global.stage.context.get_backend().get_cogl_context();
        const texture = Cogl.Texture2D.new_with_size(context, width, height);
        this.framebuffer = Cogl.Offscreen.new_with_texture(texture);
        this.framebuffer.allocate();
        this.pipeline = CoglNew.Pipeline.new(context);
        this.pipeline.set_layer_texture(0, texture);
        this.width = width;
        this.height = height;
    }
}

/**
 * Fades a background blur with its surface. GNOME Shell draws a background blur at full strength whatever the
 * surface's opacity, so a dock or menu fading in would show its whole blur from the first frame. The blur keeps its
 * radius (changing it while fading steps through GNOME's blur sizes, and thin bright lines behind, as a window's
 * border, flash), and the sharp desktop is laid back over it as much as the surface is see-through: first, before the
 * blurs, this saves what is behind the surface, and FadeMix, after them, draws it back.
 */
const FadeSave = GObject.registerClass(
class FadeSave extends Clutter.Effect {
    readonly behind = new Behind();

    override vfunc_paint_node(node: Clutter.PaintNode, paintContext: Clutter.PaintContext, _flags: Clutter.EffectPaintFlags): void {
        const actor = this.get_actor();
        if (actor === null)
            return;
        const hidden = 1 - actor.get_paint_opacity() / 255;
        this.behind.pending = hidden > 0 && this.behind.save(actor, node, paintContext) ? hidden : 0;
        node.add_child(ClutterNew.ActorNode.new(actor, -1));
    }
});
type FadeSave = InstanceType<typeof FadeSave>;

const FadeMix = GObject.registerClass(
class FadeMix extends Clutter.Effect {
    behind: Behind | null = null;

    override vfunc_paint_node(node: Clutter.PaintNode, _paintContext: Clutter.PaintContext, _flags: Clutter.EffectPaintFlags): void {
        const actor = this.get_actor();
        if (actor === null)
            return;
        const behind = this.behind;
        if (behind !== null && behind.pending > 0 && behind.pipeline !== null) {
            const level = Math.round(behind.pending * 255);
            behind.pipeline.set_color(new Cogl.Color({ red: level, green: level, blue: level, alpha: level }));
            const sharp = ClutterNew.PipelineNode.new(behind.pipeline);
            const [width, height] = actor.get_size();
            sharp.add_texture_rectangle(new Clutter.ActorBox({ x1: 0, y1: 0, x2: width, y2: height }), 0, 0, 1, 1);
            node.add_child(sharp);
            behind.pending = 0;
        }
        node.add_child(ClutterNew.ActorNode.new(actor, -1));
    }
});

/**
 * Blurs an actor with a cascade of blurs (ShellBlurStyle.cascade), one effect for each radius, the smallest applied
 * first. A background blur blurs what is already on screen when it is drawn, so each effect, drawn after the one
 * before, blurs that one's result, and fades with the actor (FadeSave); an actor blur draws its actor through its
 * effects from the last to the first.
 */
export function setBlur(actor: Clutter.Actor, radii: readonly number[], mode: Shell.BlurMode): void {
    const ordered = mode === Shell.BlurMode.BACKGROUND ? radii : [...radii].reverse();
    const current = layers(actor);
    const fading = mode === Shell.BlurMode.BACKGROUND;
    if (current.length === ordered.length && current.every(effect => effect.get_mode() === mode) && (actor.get_effect(SAVE) !== null) === fading) {
        current.forEach((effect, index) => effect.set_radius(ordered[index]!));
        return;
    }
    clearBlur(actor);
    const save = fading ? new FadeSave() : null;
    if (save !== null)
        actor.add_effect_with_name(SAVE, save);
    ordered.forEach((radius, index) =>
        actor.add_effect_with_name(`${PREFIX}-${index}`, new Shell.BlurEffect({ mode, radius, brightness: 1 })));
    if (save !== null) {
        const mix = new FadeMix();
        mix.behind = (save as FadeSave).behind;
        actor.add_effect_with_name(MIX, mix);
    }
}

export function clearBlur(actor: Clutter.Actor): void {
    for (const effect of layers(actor))
        actor.remove_effect(effect);
    actor.remove_effect_by_name(SAVE);
    actor.remove_effect_by_name(MIX);
}
