import Gio from 'gi://Gio';

/** Starts a program without waiting for it, for chores such as refreshing font caches. */
export class ProcessLauncher {
    spawn(argv: readonly string[]): void {
        try {
            Gio.Subprocess.new([...argv], Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
        } catch {
            // Not installed: the chore is skipped.
        }
    }
}
