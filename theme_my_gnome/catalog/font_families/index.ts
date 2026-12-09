import PangoCairo from 'gi://PangoCairo';

import type { Sorting } from '../sorting/index.js';

/** The font families installed, as Pango sees them. */
export class FontFamilies {
    constructor(private readonly sorting: Sorting) {}

    available(): string[] {
        return this.names(false);
    }

    monospace(): string[] {
        return this.names(true);
    }

    private names(monospaceOnly: boolean): string[] {
        const families = PangoCairo.FontMap.get_default().list_families().filter(family => !monospaceOnly || family.is_monospace);
        return this.sorting.byLowercase(this.sorting.plain([...new Set(families.map(family => family.get_name()))]), name => name);
    }
}
