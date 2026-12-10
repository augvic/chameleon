import Gdk from 'gi://Gdk';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

/** Pictures decoded at once; more only keeps the decoders busy without showing anything sooner. */
const AT_ONCE = 2;

type Shown = (texture: Gdk.Texture | null) => void;

/**
 * Small copies of pictures for the wallpaper gallery, made without holding the window up: a picture is decoded in the
 * background, a few at a time, and the small copy is kept on disk, so the gallery shows at once the next time. The
 * desktop's own thumbnails (the ones Files makes) are used when there are any.
 */
export class Thumbnails {
    private readonly queue: { path: string; shown: Shown }[] = [];
    private running = 0;
    private generation = 0;

    constructor(private readonly cacheHome: string, private readonly width: number, private readonly height: number) {}

    /** Calls shown with the small picture, or null when it cannot be read. */
    request(path: string, shown: Shown): void {
        const cached = this.cached(path);
        if (cached !== null) {
            shown(cached);
            return;
        }
        this.queue.push({ path, shown });
        this.next();
    }

    /** Forgets the pictures not decoded yet (the gallery is being filled again). */
    cancel(): void {
        this.queue.length = 0;
        this.generation++;
    }

    private next(): void {
        while (this.running < AT_ONCE && this.queue.length > 0) {
            const { path, shown } = this.queue.shift()!;
            const generation = this.generation;
            this.running++;
            this.decode(path).then(texture => {
                if (generation === this.generation)
                    shown(texture);
            }).finally(() => {
                this.running--;
                this.next();
            });
        }
    }

    private decode(path: string): Promise<Gdk.Texture | null> {
        return new Promise(resolve => {
            Gio.File.new_for_path(path).read_async(GLib.PRIORITY_LOW, null, (file, opened) => {
                let stream: Gio.FileInputStream;
                try {
                    stream = file!.read_finish(opened);
                } catch {
                    resolve(null);
                    return;
                }
                GdkPixbuf.Pixbuf.new_from_stream_at_scale_async(stream, this.width, this.height, true, null, (_source, decoded) => {
                    try {
                        const pixbuf = GdkPixbuf.Pixbuf.new_from_stream_finish(decoded!);
                        this.store(path, pixbuf);
                        resolve(Gdk.Texture.new_for_pixbuf(pixbuf));
                    } catch {
                        resolve(null);
                    } finally {
                        stream.close_async(GLib.PRIORITY_LOW, null, null);
                    }
                });
            });
        });
    }

    private cached(path: string): Gdk.Texture | null {
        const own = this.ownPath(path);
        const candidates = [own, ...['x-large', 'large'].map(size => `${this.cacheHome}/thumbnails/${size}/${this.checksum(Gio.File.new_for_path(path).get_uri())}.png`)];
        const modified = this.modified(path);
        for (const candidate of candidates) {
            // A thumbnail older than its picture shows what the picture was.
            if (modified === null || (this.modified(candidate) ?? -1) < modified)
                continue;
            try {
                return Gdk.Texture.new_from_filename(candidate);
            } catch {
                // Unreadable: decode the picture instead.
            }
        }
        return null;
    }

    private store(path: string, pixbuf: GdkPixbuf.Pixbuf): void {
        const own = this.ownPath(path);
        try {
            GLib.mkdir_with_parents(GLib.path_get_dirname(own), 0o700);
            pixbuf.savev(own, 'png', [], []);
        } catch {
            // Without the copy on disk the picture is only decoded again next time.
        }
    }

    private ownPath(path: string): string {
        return `${this.cacheHome}/theme-my-gnome/thumbnails/${this.checksum(`${path}\n${this.width}x${this.height}`)}.png`;
    }

    private checksum(text: string): string {
        return GLib.compute_checksum_for_string(GLib.ChecksumType.MD5, text, -1) ?? '';
    }

    private modified(path: string): number | null {
        try {
            return Gio.File.new_for_path(path).query_info('time::modified', Gio.FileQueryInfoFlags.NONE, null).get_attribute_uint64('time::modified');
        } catch {
            return null;
        }
    }
}
