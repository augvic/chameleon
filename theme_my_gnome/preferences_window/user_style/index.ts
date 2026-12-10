import Gdk from 'gi://Gdk';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk';

/** After the file's last write, so a write that comes in several steps is read once. */
const SETTLE_MILLISECONDS = 120;

let provider: Gtk.CssProvider | null = null;
let monitor: Gio.FileMonitor | null = null;
let pending = 0;

/**
 * Keeps the window, and every other extension's preferences, which GNOME shows in this same process, in the look
 * applied. GTK 4 reads ~/.config/gtk-4.0/gtk.css once, when the process starts, and the process stays alive after the
 * window is closed: without this, the next preferences window opens in the colors of an older look until GNOME ends
 * the process. The file is read again now and whenever it changes.
 */
export function followUserStyle(display: Gdk.Display): void {
    const path = `${GLib.get_user_config_dir()}/gtk-4.0/gtk.css`;
    const reload = () => {
        if (provider === null) {
            provider = new Gtk.CssProvider();
            // Above the user's own stylesheet GTK loaded at the start, which this one replaces.
            Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1);
        }
        if (GLib.file_test(path, GLib.FileTest.EXISTS))
            provider.load_from_path(path);
        else
            provider.load_from_string('');
    };
    reload();
    if (monitor !== null)
        return;
    monitor = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.NONE, null);
    monitor.connect('changed', () => {
        if (pending)
            GLib.source_remove(pending);
        pending = GLib.timeout_add(GLib.PRIORITY_DEFAULT, SETTLE_MILLISECONDS, () => {
            pending = 0;
            reload();
            return GLib.SOURCE_REMOVE;
        });
    });
}
