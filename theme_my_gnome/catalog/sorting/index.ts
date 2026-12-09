/** Orders names as Chameleon listed them: by their lowercase form, equal ones keeping their order. */
export class Sorting {
    byLowercase<Item>(items: readonly Item[], name: (item: Item) => string): Item[] {
        return [...items].sort((first, second) => {
            const a = name(first).toLowerCase();
            const b = name(second).toLowerCase();
            return a < b ? -1 : a > b ? 1 : 0;
        });
    }

    /** Plain code point order, as a folder's entries were listed. */
    plain(names: readonly string[]): string[] {
        return [...names].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    }
}
