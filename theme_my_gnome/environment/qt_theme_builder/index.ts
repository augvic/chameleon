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
/** The CMake modules the library cannot be built without, per Qt major version, as qt_theme/CMakeLists.txt asks for them. */
const MODULES: Readonly<Record<number, readonly string[]>> = { 6: ['Core', 'Gui', 'Widgets', 'DBus'], 5: ['Core', 'Gui', 'Widgets', 'DBus', 'ThemeSupport'] };
/** The private header the platform theme is built on, under QtGui/<version>/QtGui in Qt's include folder. */
const PRIVATE_HEADER = 'qpa/qplatformtheme.h';
/** From Qt 6.10 on, the private headers have CMake modules of their own. */
const PRIVATE_MODULE_SINCE: readonly [number, number] = [6, 10];
const STAMP = 'built-with';
/** The last lines of a failed build: what the user is shown. */
const ERROR_LINES = 6;

/**
 * Builds Theme My GNOME's Qt library (qt_theme, shipped in the extension's folder) for every Qt version installed,
 * into the extension's data, and builds it again when Qt or the library changes: the platform theme uses Qt's
 * private API, which a library built for one Qt version cannot load in another. Needs CMake, a C++ compiler and Qt's
 * development files, which come with Qt on Arch and are an add-on elsewhere.
 */
export class QtThemeBuilder {
    private installedVersions: Map<number, string> | null = null;
    private runtimeVersions: Set<number> | null = null;
    private libraryFolders: string[] | null = null;

    constructor(
        private readonly sourceDirectory: string,
        private readonly outputDirectory: string,
        private readonly buildDirectory: string,
        private readonly runner: CommandRunner,
        private readonly fileSystem: FileSystem,
        private readonly systemRoot = '/',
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

    /**
     * Each Qt major version the library can be built for, with its exact version: asked once, as Qt does not change
     * while this runs. From qmake, or from Qt's CMake modules where qmake is not installed.
     */
    versions(): Map<number, string> {
        if (this.installedVersions !== null)
            return this.installedVersions;
        const versions = new Map<number, string>();
        for (const [major, programs] of QMAKE) {
            const program = programs.find(name => this.runner.exists(name));
            const result = program === undefined ? null : this.runner.run([program, '-query', 'QT_VERSION']);
            const version = result?.succeeded ? result.stdout.trim() : this.moduleVersion(major);
            if (version?.startsWith(`${major}.`))
                versions.set(major, version);
        }
        this.installedVersions = versions;
        return versions;
    }

    /**
     * Each Qt major version apps here run on, whether or not its development files are installed: outside Arch,
     * qmake and the headers come apart from Qt, so its libraries tell.
     */
    installed(): Set<number> {
        if (this.runtimeVersions !== null)
            return this.runtimeVersions;
        const versions = this.versions();
        this.runtimeVersions = new Set(QMAKE.map(([major]) => major)
            .filter(major => versions.has(major) || this.libraries().some(folder => this.fileSystem.exists(`${folder}/libQt${major}Core.so.${major}`))));
        return this.runtimeVersions;
    }

    /** The Qt major versions installed whose development files the library needs are not all here. */
    missingDevelopment(): number[] {
        return [...this.installed()].filter(major => !this.hasDevelopment(major));
    }

    /** Whether Qt's CMake modules and private headers that the library is built with are installed for this Qt. */
    hasDevelopment(major: number): boolean {
        const version = this.moduleVersion(major);
        if (version === null)
            return false;
        const minor = Number(version.split('.')[1]);
        const privateModule = major > PRIVATE_MODULE_SINCE[0] || (major === PRIVATE_MODULE_SINCE[0] && minor >= PRIVATE_MODULE_SINCE[1]);
        const modules = [...MODULES[major] ?? [], ...(privateModule ? ['GuiPrivate'] : [])];
        return modules.every(module => this.module(major, module) !== null)
            && this.includeFolders(major).some(folder => this.fileSystem.isFile(`${folder}/QtGui/${version}/QtGui/${PRIVATE_HEADER}`));
    }

    /** The version of Qt's CMake modules installed for this Qt, which come with its development files. */
    private moduleVersion(major: number): string | null {
        const folder = this.module(major, 'Core');
        if (folder === null)
            return null;
        for (const file of [`Qt${major}CoreConfigVersionImpl.cmake`, `Qt${major}CoreConfigVersion.cmake`]) {
            const version = this.fileSystem.readText(`${folder}/${file}`)?.match(/set\(PACKAGE_VERSION "?(\d+\.\d+\.\d+)"?\)/)?.[1];
            if (version !== undefined)
                return version;
        }
        return null;
    }

    /** The folder of one of Qt's CMake modules, such as Qt6Gui, when it is installed. */
    private module(major: number, name: string): string | null {
        return this.libraries().map(folder => `${folder}/cmake/Qt${major}${name}`)
            .find(folder => this.fileSystem.isFile(`${folder}/Qt${major}${name}Config.cmake`)) ?? null;
    }

    /** The folders shared libraries are installed in: Debian's are named after the architecture. */
    private libraries(): string[] {
        if (this.libraryFolders !== null)
            return this.libraryFolders;
        const usr = this.root('usr/lib');
        this.libraryFolders = [this.root('usr/lib64'), usr, ...this.multiarch().map(name => `${usr}/${name}`)];
        return this.libraryFolders;
    }

    /** The folders Qt's headers are installed in: Arch keeps Qt 5's in include/qt. */
    private includeFolders(major: number): string[] {
        const include = this.root('usr/include');
        return [`${include}/qt${major}`, `${include}/qt`, ...this.multiarch().map(name => `${include}/${name}/qt${major}`)];
    }

    private multiarch(): string[] {
        return this.fileSystem.list(this.root('usr/lib')).filter(name => /-linux-gnu/.test(name)).sort();
    }

    private root(path: string): string {
        return `${this.systemRoot.replace(/\/$/, '')}/${path}`;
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
