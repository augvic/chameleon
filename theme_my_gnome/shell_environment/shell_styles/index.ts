import Gio from 'gi://Gio';
import St from 'gi://St';

import type { ShellStyles } from '../../backends/index.js';

/** Lays a stylesheet over GNOME Shell's own theme, and takes it away again. */
export class StShellStyles implements ShellStyles {
    private loaded: Gio.File | null = null;

    load(path: string): void {
        const file = Gio.File.new_for_path(path);
        if (this.loaded?.equal(file))
            return;
        this.clear();
        if (!file.query_exists(null))
            return;
        this.theme()?.load_stylesheet(file);
        this.loaded = file;
    }

    current(): string {
        return this.loaded?.get_path() ?? '';
    }

    clear(): void {
        if (this.loaded !== null)
            this.theme()?.unload_stylesheet(this.loaded);
        this.loaded = null;
    }

    private theme(): St.Theme | null {
        return St.ThemeContext.get_for_stage(global.stage as never).get_theme();
    }
}
