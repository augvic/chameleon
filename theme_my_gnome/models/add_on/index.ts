/** Something Theme My GNOME can do more with: a distribution package, or an extension released on GitHub. */
export interface AddOn {
    readonly key: string;
    readonly name: string;
    readonly description: string;
    readonly kind: 'package' | 'release';
}
