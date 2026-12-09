import type { ColorMath } from '../color_math/index.js';

const ROLE_ORDER = [
    'WindowText', 'Button', 'Light', 'Midlight', 'Dark', 'Mid', 'Text', 'BrightText', 'ButtonText', 'Base',
    'Window', 'Shadow', 'Highlight', 'HighlightedText', 'Link', 'LinkVisited', 'AlternateBase', 'NoRole',
    'ToolTipBase', 'ToolTipText', 'PlaceholderText',
] as const;
type Role = (typeof ROLE_ORDER)[number];
const DISABLED_TEXT_ROLES: readonly Role[] = ['WindowText', 'Text', 'ButtonText', 'PlaceholderText'];

/** The Qt palette qt5ct and qt6ct read, in Adwaita's light or dark tones with the selection color. */
export class QtPaletteBuilder {
    constructor(private readonly colorMath: ColorMath) {}

    roles(dark: boolean, selectionColor: string): Record<Role, string> {
        const math = this.colorMath;
        const selection = math.normalize(selectionColor);
        const [window, base, text, button] = dark ? ['#242424', '#1e1e1e', '#ffffff', '#353535'] : ['#f6f5f4', '#ffffff', '#1f1f1f', '#ececec'];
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
            Highlight: selection,
            HighlightedText: math.readableForeground(selection),
            Link: math.mix(selection, text, 0.15),
            LinkVisited: math.mix(selection, '#9141ac', 0.5),
            AlternateBase: math.mix(base, text, 0.04),
            NoRole: window,
            ToolTipBase: math.mix(window, text, 0.08),
            ToolTipText: text,
            PlaceholderText: math.mix(text, base, 0.45),
        };
    }

    qtCtScheme(dark: boolean, selection: string): string {
        const active = this.roles(dark, selection);
        const disabled = { ...active };
        for (const role of DISABLED_TEXT_ROLES)
            disabled[role] = this.colorMath.mix(active[role], active.Window, 0.55);
        disabled.Highlight = this.colorMath.mix(active.Highlight, active.Window, 0.5);
        const serialize = (colors: Record<Role, string>): string => ROLE_ORDER.map(role => this.colorMath.toQtArgb(colors[role])).join(', ');
        return `[ColorScheme]\nactive_colors=${serialize(active)}\ndisabled_colors=${serialize(disabled)}\ninactive_colors=${serialize(active)}\n`;
    }
}
