import type { CustomScheme } from '../../models/index.js';
import type { ColorMath } from '../color_math/index.js';

const ROLE_ORDER = [
    'WindowText', 'Button', 'Light', 'Midlight', 'Dark', 'Mid', 'Text', 'BrightText', 'ButtonText', 'Base',
    'Window', 'Shadow', 'Highlight', 'HighlightedText', 'Link', 'LinkVisited', 'AlternateBase', 'NoRole',
    'ToolTipBase', 'ToolTipText', 'PlaceholderText',
] as const;
type Role = (typeof ROLE_ORDER)[number];
const DISABLED_TEXT_ROLES: readonly Role[] = ['WindowText', 'Text', 'ButtonText', 'PlaceholderText'];

/** A Qt palette's three color groups, each with its 21 colors in QPalette::ColorRole's order. */
export interface QtPaletteGroups {
    readonly active: string[];
    readonly inactive: string[];
    readonly disabled: string[];
}

/** Qt palettes in a color scheme's colors, for Theme My GNOME's Qt platform theme. */
export class QtPaletteBuilder {
    constructor(private readonly colorMath: ColorMath) {}

    /**
     * The scheme's own palette, for Theme My GNOME's Qt platform theme: windows on its background, lists and fields on
     * its surface, its text everywhere, and the accent for selections.
     */
    schemeRoles(scheme: CustomScheme, accentColor: string): Record<Role, string> {
        const math = this.colorMath;
        const accent = math.normalize(accentColor);
        const window = math.normalize(scheme.background);
        const base = math.normalize(scheme.surface);
        const text = math.normalize(scheme.text);
        const button = math.mix(window, text, 0.1);
        return {
            WindowText: text,
            Button: button,
            Light: math.mix(button, '#ffffff', 0.25),
            Midlight: math.mix(button, '#ffffff', 0.12),
            Dark: math.mix(button, '#000000', 0.35),
            Mid: math.mix(button, '#000000', 0.2),
            Text: text,
            BrightText: '#ffffff',
            ButtonText: text,
            Base: base,
            Window: window,
            Shadow: '#000000',
            Highlight: accent,
            HighlightedText: math.readableForeground(accent),
            Link: math.mix(accent, text, 0.15),
            LinkVisited: math.mix(accent, '#9141ac', 0.5),
            AlternateBase: math.mix(base, text, 0.04),
            NoRole: window,
            ToolTipBase: math.mix(window, text, 0.08),
            ToolTipText: text,
            PlaceholderText: math.mix(text, base, 0.45),
        };
    }

    schemeGroups(scheme: CustomScheme, accent: string): QtPaletteGroups {
        const active = this.schemeRoles(scheme, accent);
        const disabled = this.disabled(active);
        const list = (colors: Record<Role, string>): string[] => ROLE_ORDER.map(role => colors[role]);
        return { active: list(active), inactive: list(active), disabled: list(disabled) };
    }

    /** Text half faded into the window, the selection dimmed: how disabled widgets look. */
    disabled(active: Record<Role, string>): Record<Role, string> {
        const disabled = { ...active };
        for (const role of DISABLED_TEXT_ROLES)
            disabled[role] = this.colorMath.mix(active[role], active.Window, 0.55);
        disabled.Highlight = this.colorMath.mix(active.Highlight, active.Window, 0.5);
        return disabled;
    }
}
