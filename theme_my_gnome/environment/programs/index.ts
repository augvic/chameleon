import GLib from 'gi://GLib';

/** Which programs are installed on the system. */
export class Programs {
    exists(name: string): boolean {
        return GLib.find_program_in_path(name) !== null;
    }
}
