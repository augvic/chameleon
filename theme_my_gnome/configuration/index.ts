import GLib from 'gi://GLib';

/**
 * Where Theme My GNOME reads and writes, from the XDG base directories, read once. THEME_MY_GNOME_SYSTEM_ROOT
 * points system paths at a scratch copy of a system, for the tests.
 */
export class Configuration {
    readonly systemRoot: string;
    readonly home: string;
    readonly configHome: string;
    readonly dataHome: string;
    readonly dataDirs: readonly string[];
    readonly cacheHome: string;
    readonly applicationData: string;
    /** Where Chameleon, the app Theme My GNOME grew from, kept its profiles and schemes. */
    readonly legacyApplicationData: string;
    readonly profilesDirectory: string;
    readonly schemesDirectory: string;
    readonly backupsDirectory: string;
    readonly wallpapersDirectory: string;
    /** The session's desktop names, lowercased, from XDG_CURRENT_DESKTOP ("gnome", or "ubuntu" then "gnome"…). */
    readonly desktopNames: readonly string[];

    constructor(environment: Readonly<Record<string, string>>) {
        this.systemRoot = environment['THEME_MY_GNOME_SYSTEM_ROOT'] || '/';
        this.home = environment['HOME'] || GLib.get_home_dir();
        this.configHome = this.xdg(environment, 'XDG_CONFIG_HOME', this.join(this.home, '.config'));
        this.dataHome = this.xdg(environment, 'XDG_DATA_HOME', this.join(this.home, '.local', 'share'));
        this.cacheHome = this.xdg(environment, 'XDG_CACHE_HOME', this.join(this.home, '.cache'));
        const dataDirs = environment['XDG_DATA_DIRS'] || '/usr/local/share:/usr/share';
        this.dataDirs = dataDirs.split(':').filter(entry => entry.startsWith('/'));
        this.applicationData = this.join(this.dataHome, 'theme-my-gnome');
        this.legacyApplicationData = this.join(this.dataHome, 'chameleon');
        this.profilesDirectory = this.join(this.applicationData, 'profiles');
        this.schemesDirectory = this.join(this.applicationData, 'schemes');
        this.backupsDirectory = this.join(this.applicationData, 'backups');
        this.wallpapersDirectory = this.join(this.dataHome, 'backgrounds', 'theme-my-gnome');
        const desktops = (environment['XDG_CURRENT_DESKTOP'] || 'GNOME').split(':').map(name => name.trim().toLowerCase()).filter(Boolean);
        this.desktopNames = desktops.length > 0 ? desktops : ['gnome'];
    }

    /** The configuration of the running process. */
    static fromProcess(): Configuration {
        const environment: Record<string, string> = {};
        for (const key of GLib.listenv())
            environment[key] = GLib.getenv(key) ?? '';
        return new Configuration(environment);
    }

    join(...parts: string[]): string {
        return GLib.build_filenamev(parts);
    }

    private xdg(environment: Readonly<Record<string, string>>, key: string, fallback: string): string {
        const value = environment[key] ?? '';
        return value.startsWith('/') ? value : fallback;
    }
}
