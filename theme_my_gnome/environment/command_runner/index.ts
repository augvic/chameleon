import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import { CommandResult } from '../../models/index.js';

/** Runs programs and waits for them: for the few that must answer, such as pkexec and fc-list. */
export interface CommandRunner {
    exists(program: string): boolean;
    run(argv: readonly string[], input?: string): CommandResult;
}

export class SubprocessRunner implements CommandRunner {
    exists(program: string): boolean {
        return program.startsWith('/') ? GLib.file_test(program, GLib.FileTest.IS_EXECUTABLE) : GLib.find_program_in_path(program) !== null;
    }

    run(argv: readonly string[], input?: string): CommandResult {
        try {
            const flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE | (input !== undefined ? Gio.SubprocessFlags.STDIN_PIPE : 0);
            const process = Gio.Subprocess.new([...argv], flags);
            const [, stdout, stderr] = process.communicate_utf8(input ?? null, null);
            return new CommandResult(process.get_exit_status(), stdout ?? '', stderr ?? '');
        } catch (error) {
            return new CommandResult(127, '', error instanceof Error ? error.message : String(error));
        }
    }
}
