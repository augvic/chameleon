import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import type { CustomScheme } from '../../models/index.js';
import type { CustomSchemeCodec } from '../../serialization/index.js';
import type { Sorting } from '../sorting/index.js';

const PREFIX = 'custom:';

/** The color schemes the user created, stored as small JSON files. */
export class CustomSchemes {
    constructor(
        private readonly configuration: Configuration,
        private readonly fileSystem: FileSystem,
        private readonly codec: CustomSchemeCodec,
        private readonly sorting: Sorting,
    ) {}

    get directory(): string {
        return this.configuration.schemesDirectory;
    }

    available(): CustomScheme[] {
        const schemes: CustomScheme[] = [];
        for (const file of this.sorting.plain(this.fileSystem.list(this.directory))) {
            if (!file.endsWith('.json') || file.length <= '.json'.length)
                continue;
            const text = this.fileSystem.readText(`${this.directory}/${file}`);
            try {
                if (text !== null)
                    schemes.push(this.codec.loads(text, file.slice(0, -'.json'.length)));
            } catch {
                continue;
            }
        }
        return this.sorting.byLowercase(schemes, scheme => scheme.name);
    }

    find(identifier: string): CustomScheme | null {
        const slug = identifier.startsWith(PREFIX) ? identifier.slice(PREFIX.length) : identifier;
        return this.available().find(scheme => scheme.slug === slug) ?? null;
    }

    findByKdeName(kdeName: string): CustomScheme | null {
        return this.available().find(scheme => scheme.kdeName === kdeName) ?? null;
    }

    path(slug: string): string {
        return `${this.directory}/${slug}.json`;
    }

    slugFor(name: string): string {
        return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'scheme';
    }

    isCustom(identifier: string): boolean {
        return identifier.startsWith(PREFIX);
    }
}
