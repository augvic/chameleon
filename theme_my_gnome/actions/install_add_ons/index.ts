import { EXTENSION_ADD_ONS, releaseUrl } from '../../catalog/index.js';
import type { ExtensionInstaller, PackageInstaller } from '../../environment/index.js';
import { BackendResult } from '../../models/index.js';
import type { AddOn } from '../../models/index.js';

/**
 * Installs the add-ons the user chose: every package at once, so the system asks for the password once, then each
 * extension. Each add-on gets its own result.
 */
export class InstallAddOns {
    constructor(private readonly packageInstaller: PackageInstaller, private readonly extensionInstaller: ExtensionInstaller) {}

    async execute(addOns: readonly AddOn[]): Promise<BackendResult[]> {
        const results: BackendResult[] = [];
        const packages = addOns.filter(addOn => addOn.kind === 'package');
        if (packages.length > 0) {
            const outcome = await this.packageInstaller.install(packages.map(addOn => addOn.key));
            const message = outcome.succeeded ? '' : this.failure(outcome.exitCode, outcome.stderr);
            results.push(...packages.map(addOn => new BackendResult(addOn.key, addOn.name, outcome.succeeded, message)));
        }
        const known = new Set(EXTENSION_ADD_ONS.map(addOn => addOn.key));
        for (const addOn of addOns.filter(candidate => candidate.kind === 'release' && known.has(candidate.key))) {
            const error = await this.extensionInstaller.installRelease(addOn.key, releaseUrl(addOn.key));
            results.push(new BackendResult(addOn.key, addOn.name, !error, error));
        }
        return results;
    }

    failure(exitCode: number, stderr: string): string {
        // pkexec answers 126 when the password dialog is dismissed, 127 when not authorized.
        if (exitCode === 126 || exitCode === 127)
            return 'The administrator password was not given.';
        const lines = stderr.trim().split('\n').filter(line => line.trim());
        return lines[lines.length - 1] ?? `The package manager stopped with code ${exitCode}.`;
    }
}
