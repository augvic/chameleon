import type { AsyncRunner } from '../async_runner/index.js';
import type { FileSystem } from '../file_system/index.js';

/**
 * Installs GNOME Shell extensions released on GitHub: the release's packed zip is downloaded and installed with
 * gnome-extensions, then enabled; GNOME Shell loads it at the next login.
 */
export class ExtensionInstaller {
    constructor(private readonly runner: AsyncRunner, private readonly fileSystem: FileSystem, private readonly downloads: string) {}

    /** '' when installed, else why not. */
    async installRelease(uuid: string, url: string): Promise<string> {
        if (!this.runner.exists('curl'))
            return 'curl is needed to download it.';
        const archive = `${this.downloads}/${uuid}.shell-extension.zip`;
        this.fileSystem.makeDirectories(this.downloads);
        const download = await this.runner.run(['curl', '--fail', '--location', '--silent', '--show-error', '--output', archive, url]);
        if (!download.succeeded)
            return `Could not download it: ${download.stderr.trim() || 'no release found'}.`;
        const installed = await this.runner.run(['gnome-extensions', 'install', '--force', archive]);
        if (this.fileSystem.isFile(archive))
            this.fileSystem.removeTree(archive);
        if (!installed.succeeded)
            return installed.stderr.trim() || 'gnome-extensions could not install it.';
        await this.runner.run(['gnome-extensions', 'enable', uuid]);
        return '';
    }
}
