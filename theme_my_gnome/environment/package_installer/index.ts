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
/** The package that provides each add-on, per family; a family missing from an entry has none in its repositories. */
const PACKAGES: Readonly<Record<string, Readonly<Record<string, string>>>> = {
    kvantum: { arch: 'kvantum', debian: 'qt-style-kvantum', fedora: 'kvantum', suse: 'kvantum-qt6' },
    'adw-gtk3': { arch: 'adw-gtk-theme', fedora: 'adw-gtk3-theme' },
    qt6ct: { arch: 'qt6ct', debian: 'qt6ct', fedora: 'qt6ct', suse: 'qt6ct' },
    breeze: { arch: 'breeze', debian: 'kde-style-breeze', fedora: 'plasma-breeze', suse: 'breeze6-style' },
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

    package(key: string): string {
        return PACKAGES[key]?.[this.family()] ?? '';
    }

    canInstall(key: string): boolean {
        const manager = MANAGERS[this.family()];
        return Boolean(this.package(key)) && manager !== undefined && this.runner.exists('pkexec') && this.runner.exists(manager[0]!);
    }

    install(keys: readonly string[]): Promise<CommandResult> {
        return this.runner.run(['pkexec', ...MANAGERS[this.family()]!, ...keys.map(key => this.package(key)).filter(Boolean)]);
    }
}
