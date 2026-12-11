/** What a GNOME Shell stylesheet template writes its colors with, for ShellGlass to read them. */
export interface GlassVocabulary {
    /** How far from the scheme's background towards its text an atom of the template is (0 to 1), or null. */
    place(atom: string): number | null;
    /** The scheme's text as rgba() channels: "240, 244, 248". */
    readonly inkRgb: string;
    /** Whether the scheme is dark, which tells which way st-lighten and st-darken go. */
    readonly dark: boolean;
    /** The surfaces that float on the desktop, by selector, and the see-through background each value becomes. */
    readonly surfaces: Readonly<Record<string, (value: string) => string>>;
}

interface Call {
    readonly name: string;
    readonly args: string[];
}

/**
 * Lets the desktop show through GNOME Shell's surfaces in a translucent scheme. The surfaces that float on the
 * desktop (the vocabulary's surfaces) take their own color at the scheme's opacity; whatever GNOME draws on them in
 * a gray of its own becomes a layer of the scheme's text, as libadwaita draws its buttons: a button GNOME draws 9% of
 * the way from the background to the text is 9% of the text over the glass, so it shades the surface without hiding
 * the desktop behind it again. A gray that is the surface's own becomes transparent.
 */
export class ShellGlass {
    apply(template: string, vocabulary: GlassVocabulary): string {
        return template.replace(/([^{}]*)\{([^{}]*)\}/g, (_block, selectors: string, body: string) => {
            const names = selectors.replace(/\/\*[\s\S]*?\*\//g, '').split(',').map(name => name.trim());
            const surface = names.map(name => vocabulary.surfaces[name]).find(found => found !== undefined);
            const glass = body.replace(/background-color:\s*([^;]+);/g, (_declaration, value: string) =>
                `background-color: ${surface !== undefined ? surface(value.trim()) : this.layered(value.trim(), vocabulary)};`);
            return `${selectors}{${glass}}`;
        });
    }

    /** A gray of the scheme as a layer of its text; other colors as they are, with the grays inside them layered. */
    layered(value: string, vocabulary: GlassVocabulary): string {
        const place = this.place(value, vocabulary);
        if (place !== null)
            return place <= 0.001 ? 'transparent' : `rgba(${vocabulary.inkRgb}, ${Number(Math.min(1, place).toFixed(3))})`;
        const call = this.call(value);
        if (call === null)
            return value;
        return `${call.name}(${call.args.map(arg => this.isAmount(arg) ? arg : this.layered(arg, vocabulary)).join(', ')})`;
    }

    /** How far towards the text a color of the template is, following St's color functions, or null. */
    place(value: string, vocabulary: GlassVocabulary): number | null {
        const atom = vocabulary.place(value);
        if (atom !== null)
            return atom;
        const call = this.call(value);
        if (call === null)
            return null;
        const towardsText: Record<string, number> = {
            '@SHADE@': 1, '@DEEPEN@': -1, 'st-lighten': vocabulary.dark ? 1 : -1, 'st-darken': vocabulary.dark ? -1 : 1,
        };
        const [first, second, third] = call.args;
        if (call.name in towardsText && call.args.length === 2 && this.isAmount(second!)) {
            const inner = this.place(first!, vocabulary);
            return inner === null ? null : Math.max(0, inner + towardsText[call.name]! * this.amount(second!));
        }
        // st-mix(a, b, n%) is n% of a over b.
        if (call.name === 'st-mix' && call.args.length === 3 && this.isAmount(third!)) {
            const a = this.place(first!, vocabulary);
            const b = this.place(second!, vocabulary);
            const weight = this.amount(third!);
            return a === null || b === null ? null : a * weight + b * (1 - weight);
        }
        return null;
    }

    private isAmount(text: string): boolean {
        return /^[\d.]+%?$/.test(text);
    }

    private amount(text: string): number {
        return text.endsWith('%') ? Number(text.slice(0, -1)) / 100 : Number(text);
    }

    /** A function call, its arguments split at their own commas only. */
    private call(value: string): Call | null {
        const match = /^([@\w-]+)\(([\s\S]*)\)$/.exec(value);
        if (match === null)
            return null;
        const args: string[] = [];
        let depth = 0;
        let current = '';
        for (const character of match[2]!) {
            if (character === ',' && depth === 0) {
                args.push(current.trim());
                current = '';
                continue;
            }
            if (character === '(')
                depth++;
            else if (character === ')')
                depth--;
            current += character;
        }
        args.push(current.trim());
        return { name: match[1]!, args };
    }
}
