import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import { CommandResult } from '../../models/index.js';

/** Runs programs without blocking, for long ones such as package managers. */
export class AsyncRunner {
    exists(program: string): boolean {
        return GLib.find_program_in_path(program) !== null;
    }

    run(argv: readonly string[]): Promise<CommandResult> {
        return new Promise(resolve => {
            let process: Gio.Subprocess;
            try {
                process = Gio.Subprocess.new([...argv], Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE);
            } catch (error) {
                resolve(new CommandResult(127, '', error instanceof Error ? error.message : String(error)));
                return;
            }
            process.communicate_utf8_async(null, null, (_source, result) => {
                try {
                    const [, stdout, stderr] = process.communicate_utf8_finish(result);
                    resolve(new CommandResult(process.get_exit_status(), stdout ?? '', stderr ?? ''));
                } catch (error) {
                    resolve(new CommandResult(1, '', error instanceof Error ? error.message : String(error)));
                }
            });
        });
    }
}
