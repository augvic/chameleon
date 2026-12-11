import type { CommandResult } from '../../models/index.js';
import type { AsyncRunner } from '../async_runner/index.js';
import type { FileSystem } from '../file_system/index.js';

/** Each family's package manager, run as administrator, installing without questions of its own. */
const MANAGERS: Readonly<Record<string, readonly string[]>> = {
    arch: ['pacman', '-S', '--needed', '--noconfirm'],
    debian: ['apt-get', 'install', '-y'],
    fedora: ['dnf', 'install', '-y'],
    suse: ['zypper', '--non-interactive', 'install'],
};
/**
 * The packages that provide each add-on, per family; a family missing from an entry has none in its repositories.
 * Qt's development files come with Qt on Arch; openSUSE names the Qt 5 ones by the CMake modules they provide.
 */
const PACKAGES: Readonly<Record<string, Readonly<Record<string, string | readonly string[]>>>> = {
    'adw-gtk3': { arch: 'adw-gtk-theme', fedora: 'adw-gtk3-theme' },
    fontconfig: { arch: 'fontconfig', debian: 'fontconfig', fedora: 'fontconfig', suse: 'fontconfig' },
    'gtk-update-icon-cache': { arch: 'gtk-update-icon-cache', debian: 'gtk-update-icon-cache', fedora: 'gtk-update-icon-cache', suse: 'gtk3-tools' },
    cmake: { arch: 'cmake', debian: 'cmake', fedora: 'cmake', suse: 'cmake' },
    'cxx-compiler': { arch: 'gcc', debian: 'g++', fedora: 'gcc-c++', suse: 'gcc-c++' },
    'qt6-dev': {
        debian: ['qt6-base-dev', 'qt6-base-private-dev', 'qt6-wayland-dev', 'qt6-wayland-private-dev'],
        fedora: ['qt6-qtbase-devel', 'qt6-qtbase-private-devel', 'qt6-qtwayland-devel'],
        suse: ['qt6-base-devel', 'qt6-base-private-devel'],
    },
    'qt5-dev': {
        debian: ['qtbase5-dev', 'qtbase5-private-dev'],
        fedora: ['qt5-qtbase-devel', 'qt5-qtbase-private-devel'],
        suse: ['cmake(Qt5Core)', 'cmake(Qt5Gui)', 'cmake(Qt5Widgets)', 'cmake(Qt5DBus)', 'libQt5Gui-private-headers-devel', 'libQt5PlatformSupport-private-headers-devel'],
    },
};
const ALIASES: Readonly<Record<string, string>> = {
    ubuntu: 'debian', opensuse: 'suse', 'opensuse-tumbleweed': 'suse', 'opensuse-leap': 'suse', rhel: 'fedora', centos: 'fedora',
};

/**
 * Installs add-on packages with the distribution's own package manager, through pkexec, so the system asks for the
 * administrator password once for all of them. The family comes from /etc/os-release (ID, then ID_LIKE), so
 * derivatives (Manjaro, Ubuntu, Mint, Nobara, …) are recognized too.
 */
export class PackageInstaller {
    constructor(private readonly runner: AsyncRunner, private readonly fileSystem: FileSystem, private readonly systemRoot: string) {}

    family(): string {
        const text = this.fileSystem.readText(`${this.systemRoot.replace(/\/$/, '')}/etc/os-release`) ?? '';
        const fields = Object.fromEntries(text.split('\n').filter(line => line.includes('=')).map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1).replace(/^"|"$/g, '')]));
        for (const name of [fields['ID'] ?? '', ...(fields['ID_LIKE'] ?? '').split(/\s+/)]) {
            const family = ALIASES[name] ?? name;
            if (family in MANAGERS)
                return family;
        }
        return '';
    }

    /** The packages that provide an add-on here: none when the distribution has none. */
    packages(key: string): readonly string[] {
        const names = PACKAGES[key]?.[this.family()] ?? [];
        return typeof names === 'string' ? [names] : names;
    }

    canInstall(key: string): boolean {
        const manager = MANAGERS[this.family()];
        return this.packages(key).length > 0 && manager !== undefined && this.runner.exists('pkexec') && this.runner.exists(manager[0]!);
    }

    hasProgram(program: string): boolean {
        return this.runner.exists(program);
    }

    install(keys: readonly string[]): Promise<CommandResult> {
        return this.runner.run(['pkexec', ...MANAGERS[this.family()]!, ...new Set(keys.flatMap(key => this.packages(key)))]);
    }
}
