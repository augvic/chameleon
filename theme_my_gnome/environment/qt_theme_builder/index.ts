import GLib from 'gi://GLib';

import { CommandFailedError } from '../../errors/index.js';
import type { CommandRunner } from '../command_runner/index.js';
import type { FileSystem } from '../file_system/index.js';

/** Each Qt major version and the programs that tell which version of it is installed. */
const QMAKE: ReadonlyArray<readonly [number, readonly string[]]> = [[6, ['qmake6', 'qmake-qt6']], [5, ['qmake-qt5', 'qmake5']]];
/** The two plugins the library always builds, in the folders Qt looks for them in. */
const PLUGINS: ReadonlyArray<readonly [string, string]> = [['platformthemes', 'libthememygnome.so'], ['styles', 'libthememygnome-style.so']];
/** The title bar for Wayland, built for Qt 6 when its Wayland headers are installed. */
const DECORATION: readonly [string, string] = ['wayland-decoration-client', 'libthememygnome-decoration.so'];
const STAMP = 'built-with';
/** The last lines of a failed build: what the user is shown. */
const ERROR_LINES = 6;

/**
 * Builds Theme My GNOME's Qt library (qt_theme, shipped in the extension's folder) for every Qt version installed,
 * into the extension's data, and builds it again when Qt or the library changes: the platform theme uses Qt's
 * private API, which a library built for one Qt version cannot load in another. Needs CMake, a C++ compiler and Qt's
 * development files, which come with Qt on Arch.
 */
export class QtThemeBuilder {
    private installedVersions: Map<number, string> | null = null;

    constructor(
        private readonly sourceDirectory: string,
        private readonly outputDirectory: string,
        private readonly buildDirectory: string,
        private readonly runner: CommandRunner,
        private readonly fileSystem: FileSystem,
    ) {}

    /** Whether the library's sources, CMake and at least one Qt are here. */
    canBuild(): boolean {
        return this.fileSystem.isFile(`${this.sourceDirectory}/CMakeLists.txt`) && this.runner.exists('cmake') && this.versions().size > 0;
    }

    /** The plugin folders built so far, for QT_PLUGIN_PATH: Qt skips a plugin built for its other major version. */
    pluginPaths(): string[] {
        return QMAKE.map(([major]) => major).filter(major => this.isInstalled(major)).map(major => this.pluginPath(major));
    }

    /** Builds the library for each Qt it is not built for yet, as it is now; the Qt versions it failed for throw. */
    ensure(): void {
        const failures: string[] = [];
        for (const [major, version] of this.versions()) {
            if (this.isCurrent(major, version))
                continue;
            try {
                this.build(major, version);
            } catch (error) {
                failures.push(error instanceof Error ? error.message : String(error));
            }
        }
        if (failures.length > 0)
            throw new CommandFailedError(failures.join('\n'));
    }

    /** Whether everything is built for the Qt versions installed now and the library as it is. */
    isUpToDate(): boolean {
        return [...this.versions()].every(([major, version]) => this.isCurrent(major, version));
    }

    /** Whether the title bar for Qt apps on Wayland is built, for QT_WAYLAND_DECORATION. */
    hasDecoration(): boolean {
        return this.pluginPaths().some(path => this.fileSystem.isFile(`${path}/${DECORATION[0]}/${DECORATION[1]}`));
    }

    pluginPath(major: number): string {
        return `${this.outputDirectory}/qt${major}/plugins`;
    }

    /** Each Qt major version installed, with its exact version: asked once, as Qt does not change while this runs. */
    versions(): Map<number, string> {
        if (this.installedVersions !== null)
            return this.installedVersions;
        const versions = new Map<number, string>();
        for (const [major, programs] of QMAKE) {
            const program = programs.find(name => this.runner.exists(name));
            if (program === undefined)
                continue;
            const result = this.runner.run([program, '-query', 'QT_VERSION']);
            const version = result.stdout.trim();
            if (result.succeeded && version.startsWith(`${major}.`))
                versions.set(major, version);
        }
        this.installedVersions = versions;
        return versions;
    }

    isCurrent(major: number, version: string): boolean {
        return this.isInstalled(major) && this.fileSystem.readText(`${this.outputDirectory}/qt${major}/${STAMP}`) === this.stamp(version);
    }

    private isInstalled(major: number): boolean {
        return PLUGINS.every(([folder, file]) => this.fileSystem.isFile(`${this.pluginPath(major)}/${folder}/${file}`));
    }

    private build(major: number, version: string): void {
        // From scratch: a build made for another Qt version keeps that version's private headers in CMake's cache.
        const build = `${this.buildDirectory}/qt${major}`;
        if (this.fileSystem.exists(build))
            this.fileSystem.removeTree(build);
        const generator = this.runner.exists('ninja') ? ['-G', 'Ninja'] : [];
        this.run(major, ['cmake', '-S', this.sourceDirectory, '-B', build, ...generator, `-DQT_MAJOR=${major}`, '-DCMAKE_BUILD_TYPE=Release']);
        this.run(major, ['cmake', '--build', build, '--parallel']);
        const decoration = `${this.pluginPath(major)}/${DECORATION[0]}/${DECORATION[1]}`;
        if (this.fileSystem.exists(decoration))
            this.fileSystem.removeTree(decoration);
        const built = this.fileSystem.isFile(`${build}/plugins/${DECORATION[0]}/${DECORATION[1]}`) ? [...PLUGINS, DECORATION] : PLUGINS;
        for (const [folder, file] of built) {
            // Apps that are open keep the old file loaded: it is replaced, never written over.
            const target = `${this.pluginPath(major)}/${folder}/${file}`;
            this.fileSystem.copy(`${build}/plugins/${folder}/${file}`, `${target}.new`);
            if (this.fileSystem.exists(target))
                this.fileSystem.removeTree(target);
            this.fileSystem.rename(`${target}.new`, target);
        }
        this.fileSystem.writeText(`${this.outputDirectory}/qt${major}/${STAMP}`, this.stamp(version));
        this.fileSystem.removeTree(build);
    }

    private run(major: number, argv: readonly string[]): void {
        const result = this.runner.run(argv);
        if (result.succeeded)
            return;
        const output = `${result.stdout}\n${result.stderr}`.trim().split('\n').slice(-ERROR_LINES).join('\n');
        throw new CommandFailedError(`Theme My GNOME's Qt ${major} library could not be built:\n${output}`);
    }

    /** The Qt version and the library's sources the plugins were built from. */
    stamp(version: string): string {
        const checksum = new GLib.Checksum(GLib.ChecksumType.SHA256);
        for (const path of this.sources(this.sourceDirectory)) {
            checksum.update(new TextEncoder().encode(`${path.slice(this.sourceDirectory.length)}\0`));
            checksum.update(this.fileSystem.readBytes(path) ?? new Uint8Array());
        }
        return `${version}\n${checksum.get_string() ?? ''}\n`;
    }

    private sources(directory: string): string[] {
        return this.fileSystem.list(directory).sort().flatMap(name => {
            const path = `${directory}/${name}`;
            return this.fileSystem.isDirectory(path) ? this.sources(path) : [path];
        });
    }
}
