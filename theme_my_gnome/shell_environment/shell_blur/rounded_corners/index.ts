import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Mtk from 'gi://Mtk';
import St from 'gi://St';

/** Constructors the GObject introspection data has, and the typings leave out. */
interface CoglConstructors {
    Pipeline: { new: (context: Cogl.Context) => Cogl.Pipeline };
    Snippet: { new: (hook: Cogl.SnippetHook, declarations: string, post: string) => Cogl.Snippet };
}
interface ClutterConstructors {
    ActorNode: { new: (actor: Clutter.Actor, opacity: number) => Clutter.PaintNode };
    BlitNode: { new: (source: Cogl.Framebuffer) => Clutter.PaintNode & { add_blit_rectangle(srcX: number, srcY: number, dstX: number, dstY: number, width: number, height: number): void } };
    PipelineNode: { new: (pipeline: Cogl.Pipeline) => Clutter.PaintNode };
}
const CoglNew = Cogl as unknown as CoglConstructors;
const ClutterNew = Clutter as unknown as ClutterConstructors;

/**
 * Puts the saved desktop back outside the corner's curve: the corner square is drawn over the blur with, at each
 * pixel, how far outside the curve it is as its coverage. Texture coordinates run over the square; the curve's
 * center is where the corner's circle is centered in it.
 */
const DECLARATIONS = 'uniform float tmg_radius; uniform float tmg_center_x; uniform float tmg_center_y;';
const POST = `
    vec2 tmg_point = cogl_tex_coord0_in.st * tmg_radius;
    float tmg_outside = clamp(distance(tmg_point, vec2(tmg_center_x, tmg_center_y)) - tmg_radius + 0.5, 0.0, 1.0);
    cogl_color_out = vec4(cogl_color_out.rgb, 1.0) * tmg_outside;`;

/** The corners in St's order, each with where it sits (0 left or top, 1 right or bottom). */
const CORNERS: readonly [St.Corner, number, number][] = [
    [St.Corner.TOPLEFT, 0, 0], [St.Corner.TOPRIGHT, 1, 0], [St.Corner.BOTTOMRIGHT, 1, 1], [St.Corner.BOTTOMLEFT, 0, 1],
];

interface Saved {
    size: number;
    framebuffer: Cogl.Framebuffer;
    pipeline: Cogl.Pipeline;
}

/**
 * Rounds a background blur's corners as its surface is rounded. GNOME Shell blurs a rectangle, and a rounded menu,
 * dock or notification shows blurred square corners outside its own. Put first on the surface, before its blurs: it
 * saves the desktop under each corner as it is before the blur, lets the blur and the surface draw, and then draws the
 * saved corner back outside the surface's curve. A surface without rounded corners is drawn as it would be.
 */
export const RoundedCorners = GObject.registerClass(
class RoundedCorners extends Clutter.Effect {
    private saved = new Map<St.Corner, Saved>();
    private warned = false;

    override vfunc_paint_node(node: Clutter.PaintNode, paintContext: Clutter.PaintContext, _flags: Clutter.EffectPaintFlags): void {
        const actor = this.get_actor();
        if (actor === null)
            return;
        const restores: Clutter.PaintNode[] = [];
        try {
            this.save(actor, node, paintContext, restores);
        } catch (error) {
            restores.length = 0;
            // Once: it would fail again on every frame.
            if (!this.warned)
                console.warn(`[theme-my-gnome] Could not round a blur: ${error instanceof Error ? error.message : String(error)}`);
            this.warned = true;
        }
        node.add_child(ClutterNew.ActorNode.new(actor, -1));
        for (const restore of restores)
            node.add_child(restore);
    }

    private save(actor: Clutter.Actor, node: Clutter.PaintNode, paintContext: Clutter.PaintContext, restores: Clutter.PaintNode[]): void {
        if (!(actor instanceof St.Widget))
            return;
        // The monitor being drawn: the one whose framebuffer this is (a screenshot draws to none of them, unrounded).
        const source = paintContext.get_framebuffer();
        const view = actor.peek_stage_views().find(candidate => candidate.get_framebuffer() === source || candidate.get_onscreen() === source);
        if (view === undefined)
            return;
        const themeNode = actor.get_theme_node();
        const corners = CORNERS.map(([corner, right, bottom]) => [corner, right, bottom, themeNode.get_border_radius(corner)] as const)
            .filter(([, , , radius]) => radius > 0);
        if (corners.length === 0)
            return;
        const scale = view.get_scale();
        const layout = new Mtk.Rectangle();
        view.get_layout(layout);
        const extents = actor.get_transformed_extents();
        const left = Math.round((extents.get_x() - layout.x) * scale);
        const top = Math.round((extents.get_y() - layout.y) * scale);
        const width = Math.round(extents.get_width() * scale);
        const height = Math.round(extents.get_height() * scale);
        const [localWidth, localHeight] = actor.get_size();
        for (const [corner, right, bottom, logical] of corners) {
            const radius = Math.min(logical, localWidth / 2, localHeight / 2);
            const size = Math.ceil(radius * scale);
            if (size <= 0)
                continue;
            const saved = this.corner(corner, size);
            // The desktop under the corner, before anything of the surface is drawn.
            const blit = ClutterNew.BlitNode.new(source);
            blit.add_blit_rectangle(left + right * (width - size), top + bottom * (height - size), 0, 0, size, size);
            const layer = Clutter.LayerNode.new_to_framebuffer(saved.framebuffer, saved.pipeline);
            layer.add_child(blit);
            node.add_child(layer);
            // Drawn back afterwards, outside the curve.
            const drawn = size / scale;
            saved.pipeline.set_uniform_1f(saved.pipeline.get_uniform_location('tmg_radius'), drawn);
            saved.pipeline.set_uniform_1f(saved.pipeline.get_uniform_location('tmg_center_x'), right ? 0 : drawn);
            saved.pipeline.set_uniform_1f(saved.pipeline.get_uniform_location('tmg_center_y'), bottom ? 0 : drawn);
            const restore = ClutterNew.PipelineNode.new(saved.pipeline);
            const x = right * (localWidth - drawn);
            const y = bottom * (localHeight - drawn);
            restore.add_texture_rectangle(new Clutter.ActorBox({ x1: x, y1: y, x2: x + drawn, y2: y + drawn }), 0, 0, 1, 1);
            restores.push(restore);
        }
    }

    /** A texture for one corner, made again only when the corner's size changes. */
    private corner(corner: St.Corner, size: number): Saved {
        const kept = this.saved.get(corner);
        if (kept !== undefined && kept.size === size)
            return kept;
        const context = global.stage.context.get_backend().get_cogl_context();
        const texture = Cogl.Texture2D.new_with_size(context, size, size);
        const framebuffer = Cogl.Offscreen.new_with_texture(texture);
        framebuffer.allocate();
        const pipeline = CoglNew.Pipeline.new(context);
        pipeline.set_layer_texture(0, texture);
        pipeline.add_snippet(CoglNew.Snippet.new(Cogl.SnippetHook.FRAGMENT, DECLARATIONS, POST));
        const saved = { size, framebuffer, pipeline };
        this.saved.set(corner, saved);
        return saved;
    }
});
