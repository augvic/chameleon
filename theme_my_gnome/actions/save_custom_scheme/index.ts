import type { CustomSchemes } from '../../catalog/index.js';
import type { Configuration } from '../../configuration/index.js';
import type { FileSystem } from '../../environment/index.js';
import { SafeError } from '../../errors/index.js';
import { CustomScheme } from '../../models/index.js';
import type { SchemeValues } from '../../models/index.js';
import type { ColorMath, CustomSchemeBuilder } from '../../palette/index.js';
import { MINIMUM_OPACITY } from '../../serialization/index.js';
import type { CustomSchemeCodec } from '../../serialization/index.js';

export interface SchemeChoice {
    name: string;
    background: string;
    surface: string;
    header: string;
    text: string;
    opacity?: number;
    blur?: number;
    /** What a scheme made from another one started as, to reset to; a new scheme's own values when left out. */
    original?: SchemeValues;
}

/** Stores a custom scheme and writes its KDE color scheme right away, so Qt lists it at once. */
export class SaveCustomScheme {
    private readonly kdeDirectory: string;

    constructor(
        configuration: Configuration,
        private readonly customSchemes: CustomSchemes,
        private readonly codec: CustomSchemeCodec,
        private readonly builder: CustomSchemeBuilder,
        private readonly colorMath: ColorMath,
        private readonly fileSystem: FileSystem,
    ) {
        this.kdeDirectory = configuration.join(configuration.dataHome, 'color-schemes');
    }

    execute(choice: SchemeChoice, replacing: CustomScheme | null = null): CustomScheme {
        const name = choice.name.trim();
        if (!name)
            throw new SafeError('Give the color scheme a name.');
        const math = this.colorMath;
        const bright = (color: string) => math.luminance(color) > 0.5;
        const deep = (color: string) => math.luminance(color) < 0.05;
        if ((bright(choice.background) && bright(choice.text)) || (deep(choice.background) && deep(choice.text)))
            throw new SafeError('The text color has too little contrast with the background to be readable.');
        const slug = replacing?.slug ?? this.uniqueSlug(name);
        const made = new CustomScheme(
            name, slug, math.normalize(choice.background), math.normalize(choice.surface), math.normalize(choice.header), math.normalize(choice.text),
            Math.max(MINIMUM_OPACITY, Math.min(100, choice.opacity ?? 100)), Math.max(0, Math.min(100, choice.blur ?? 0)),
        );
        // What it was when made stays through every edit; one saved before that was kept starts from what it was before this edit.
        const original = replacing === null ? choice.original ?? made.values : replacing.original ?? replacing.values;
        const scheme = new CustomScheme(name, slug, made.background, made.surface, made.header, made.text, made.opacity, made.blur, original);
        this.fileSystem.writeText(this.customSchemes.path(slug), this.codec.dumps(scheme));
        this.fileSystem.writeText(`${this.kdeDirectory}/${scheme.kdeName}.colors`, this.builder.renderKde(this.builder.kdeSections(scheme)));
        return scheme;
    }

    uniqueSlug(name: string): string {
        const base = this.customSchemes.slugFor(name);
        let slug = base;
        for (let counter = 2; this.fileSystem.exists(this.customSchemes.path(slug)); counter++)
            slug = `${base}-${counter}`;
        return slug;
    }
}
