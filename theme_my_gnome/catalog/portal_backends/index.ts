import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { PortalBackend } from '../../models/index.js';
import type { Sorting } from '../sorting/index.js';

const KNOWN_INTERFACES = [
    'org.freedesktop.impl.portal.FileChooser',
    'org.freedesktop.impl.portal.AppChooser',
    'org.freedesktop.impl.portal.Screenshot',
    'org.freedesktop.impl.portal.ScreenCast',
    'org.freedesktop.impl.portal.RemoteDesktop',
    'org.freedesktop.impl.portal.Print',
    'org.freedesktop.impl.portal.Notification',
    'org.freedesktop.impl.portal.Inhibit',
    'org.freedesktop.impl.portal.Access',
    'org.freedesktop.impl.portal.Account',
    'org.freedesktop.impl.portal.Email',
    'org.freedesktop.impl.portal.Wallpaper',
    'org.freedesktop.impl.portal.Secret',
    'org.freedesktop.impl.portal.GlobalShortcuts',
    'org.freedesktop.impl.portal.Background',
];
const FILE_CHOOSER = 'org.freedesktop.impl.portal.FileChooser';
/**
 * The dialogs a portal backend draws for apps. Only these go to the chosen backend: the rest (screen sharing and
 * recording, screenshots, remote desktop, global shortcuts, input capture, the keyring...) needs GNOME's compositor
 * and session, and KDE's backend cannot do it outside Plasma (OBS, browsers and meeting apps got no screen to share).
 */
export const DIALOG_INTERFACES = ['org.freedesktop.impl.portal.FileChooser', 'org.freedesktop.impl.portal.AppChooser', 'org.freedesktop.impl.portal.Print'];
/** Comments in portals.conf that say what the profile chose, read back when the system's look is captured. */
export const DIALOGS_MARK = '# dialogs=';
export const OWN_MARK = '# chosen=';

/** On GNOME, dialogs are drawn by GNOME itself, plain GTK or KDE; other desktops' portals do not run here. */
const DIALOG_PROVIDERS = new Set(['gnome', 'gtk', 'kde']);
const LABELS: Readonly<Record<string, string>> = {
    gnome: 'GNOME (GTK)',
    gtk: 'GTK',
    kde: 'KDE (Qt)',
    'gnome-keyring': 'GNOME Keyring',
    kwallet: 'KWallet',
};
/** Answered from GNOME's own settings, so apps follow the color scheme. */
const APPEARANCE_INTERFACES = new Set(['org.freedesktop.impl.portal.Settings']);

/** The xdg-desktop-portal backends installed, which ones can draw dialogs, and which one GNOME uses by default. */
export class PortalBackends {
    constructor(private readonly configuration: Configuration, private readonly fileSystem: FileSystem, private readonly sorting: Sorting) {}

    shareRoots(): string[] {
        return this.configuration.dataDirs.map(directory => `${directory}/xdg-desktop-portal`).filter(root => this.fileSystem.isDirectory(root));
    }

    available(): PortalBackend[] {
        const backends = new Map<string, PortalBackend>();
        for (const root of this.shareRoots())
            for (const file of this.sorting.plain(this.fileSystem.list(`${root}/portals`)))
                if (file.endsWith('.portal') && !backends.has(file.slice(0, -'.portal'.length)))
                    backends.set(file.slice(0, -'.portal'.length), this.parse(`${root}/portals/${file}`));
        return [...backends.values()];
    }

    parse(portalFile: string): PortalBackend {
        let interfaces: string[] = [];
        let useIn: string[] = [];
        for (const line of (this.fileSystem.readText(portalFile) ?? '').split(/\r\n|\r|\n/)) {
            const separator = line.indexOf('=');
            const key = (separator < 0 ? line : line.slice(0, separator)).trim();
            const items = (separator < 0 ? '' : line.slice(separator + 1)).split(';').map(item => item.trim()).filter(Boolean);
            if (key === 'Interfaces')
                interfaces = items;
            else if (key === 'UseIn')
                useIn = items;
        }
        const file = portalFile.slice(portalFile.lastIndexOf('/') + 1);
        return new PortalBackend(file.slice(0, -'.portal'.length), interfaces, useIn);
    }

    label(name: string): string {
        return LABELS[name] ?? name.replaceAll('-', ' ').replace(/\b\w/g, letter => letter.toUpperCase());
    }

    /**
     * Backends that draw dialogs, the only sensible defaults. The plain GTK backend is hidden when GNOME's is there,
     * since GNOME's already draws its dialogs with GTK.
     */
    dialogProviders(): PortalBackend[] {
        const providers = this.available().filter(backend => DIALOG_PROVIDERS.has(backend.name) && backend.interfaces.includes(FILE_CHOOSER));
        const names = new Set(providers.map(backend => backend.name));
        return providers.filter(backend => !(backend.name === 'gtk' && names.has('gnome')));
    }

    systemDefaultLabel(): string {
        const names = this.systemDefault().split(';').filter(Boolean);
        return names.length > 0 ? this.label(names[0]!) : 'none';
    }

    interfaces(): string[] {
        const offered = new Set(this.available().flatMap(backend => backend.interfaces).filter(name => !APPEARANCE_INTERFACES.has(name)));
        const ordered = KNOWN_INTERFACES.filter(name => offered.has(name));
        return [...ordered, ...this.sorting.plain([...offered].filter(name => !ordered.includes(name)))];
    }

    /** The system's portals.conf for this desktop ([preferred]: its default and its lines for single interfaces). */
    systemPreferred(): Record<string, string> {
        for (const root of this.shareRoots())
            for (const name of this.configuration.desktopNames) {
                const text = this.fileSystem.readText(`${root}/${name}-portals.conf`);
                if (text === null)
                    continue;
                const preferred: Record<string, string> = {};
                let inPreferred = false;
                for (const line of text.split(/\r\n|\r|\n/)) {
                    const trimmed = line.trim();
                    if (trimmed.startsWith('['))
                        inPreferred = trimmed === '[preferred]';
                    const separator = trimmed.indexOf('=');
                    if (inPreferred && separator > 0 && !trimmed.startsWith('#'))
                        preferred[trimmed.slice(0, separator).trim()] = trimmed.slice(separator + 1).trim();
                }
                return preferred;
            }
        return {};
    }

    systemDefault(): string {
        for (const root of this.shareRoots())
            for (const name of this.configuration.desktopNames) {
                const config = `${root}/${name}-portals.conf`;
                for (const line of (this.fileSystem.readText(config) ?? '').split(/\r\n|\r|\n/)) {
                    const separator = line.indexOf('=');
                    if (separator >= 0 && line.slice(0, separator).trim() === 'default')
                        return line.slice(separator + 1).trim();
                }
            }
        const names = this.available().map(backend => backend.name);
        return names.includes('gtk') ? 'gtk' : (names[0] ?? '');
    }
}
