// Builds theme_my_gnome/backends/gnome_shell_theme/shell.css.in from the installed GNOME Shell's dark stylesheet:
// every rule that colors the Shell's menus, dialogs, notifications, popups and widgets, with GNOME's own selectors so
// its cascade is kept whole, and each gray replaced by its place between the color scheme's background and text.
// Run it again when GNOME Shell changes its theme: gjs -m tools/shell_template.js
// theme-my-gnome-login-screen does the same for GDM, in Python: keep both in step (the tests compare them).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const RESOURCE = ARGV[0] ?? '/usr/share/gnome-shell/gnome-shell-theme.gresource';
const OUTPUT = ARGV[1] ?? 'theme_my_gnome/backends/gnome_shell_theme/shell.css.in';

/** Drawn elsewhere (the overview template, the top bar's rules, the blur) or not part of the desktop a scheme dresses. */
const SKIP = new RegExp([
    'login-dialog', 'unlock-dialog', 'unlockDialog', 'lockDialogGroup', 'screen-shield', 'web-login', 'parental-controls',
    'LookingGlass', '\\.lg-', 'screenshot-ui', 'select-area', 'magnifier', 'ripple', 'pie-timer', 'lightbox',
    'welcome-dialog-image', 'url-highlighter', 'icon-dropshadow', 'tile-preview', '^\\.hidden', '^\\.horizontal',
    '^\\.vertical', '#panel', '#overviewGroup', '#dash', '\\.dash-background', '\\.dash-separator', '\\.dash-item-container',
    'search', 'app-folder', 'overview-tile', 'app-grid', 'icon-grid', 'page-indicator', 'page-navigation',
    'workspace-thumbnail', 'workspace-background', 'workspace-animation', 'apps-scroll-view', 'secondary-monitor-workspaces',
    'window-picker', 'qr-code', 'user-icon',
].join('|'));
const COLOR_PROPERTIES = new Set(['color', 'background-color', 'background', 'border-color', 'border', 'border-top',
    'border-bottom', 'border-left', 'border-right', 'box-shadow', 'outline', 'text-shadow', 'icon-shadow', 'caret-color',
    'selection-background-color', 'selected-color', '-barlevel-background-color', '-barlevel-active-background-color',
    '-barlevel-overdrive-color', '-barlevel-border-color', '-barlevel-active-border-color',
    '-barlevel-overdrive-border-color', '-slider-handle-border-color', 'warning-color', 'error-color', 'success-color']);
/** GNOME's dark menus and dialogs: the gray a scheme's background takes the place of. */
const BASE = [0x36, 0x36, 0x3a];
/** The menus' own background comes from the top bar's rules or the blur's tint. */
const OWN_BACKGROUND = new Set(['.popup-menu-content', '.quick-settings']);

const average = rgb => (rgb[0] + rgb[1] + rgb[2]) / 3;
const isGray = rgb => Math.max(...rgb) - Math.min(...rgb) <= 8 && average(rgb) > 0;
const place = rgb => {
    const value = (average(rgb) - average(BASE)) / (255 - average(BASE));
    return `${value >= 0 ? '+' : '-'}${Math.abs(value).toFixed(3)}`;
};

/**
 * GNOME's tooltips and window captions sit on black whatever its style, with its light text: they take the scheme's
 * background instead, at GNOME's opacity, so the scheme's text stays readable on them in light schemes too.
 */
const BLACK_BACKGROUND = /rgba\(0, 0, 0, (0\.[5-9]\d*|1)\)/g;

function recolor(property, value) {
    if (property.startsWith('background'))
        value = value.replace(BLACK_BACKGROUND, (_match, alpha) => `rgba(@TONE_RGB+0.000@, ${alpha})`);
    let result = value.replaceAll('st-mix(-st-accent-color, #ffffff, 60%)', '@ACCENT_INK@')
        .replaceAll('st-lighten(', '@SHADE@(').replaceAll('st-darken(', '@DEEPEN@(');
    result = result.replace(/rgba\((\d+), (\d+), (\d+), ([\d.]+)\)/g, (match, red, green, blue, alpha) => {
        const rgb = [red, green, blue].map(Number);
        return isGray(rgb) ? `rgba(@TONE_RGB${place(rgb)}@, ${alpha})` : match;
    });
    return result.replace(/#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g, (match, digits) => {
        const full = digits.length === 3 ? [...digits].map(digit => digit + digit).join('') : digits;
        const rgb = [0, 2, 4].map(index => Number.parseInt(full.slice(index, index + 2), 16));
        return isGray(rgb) ? `@TONE${place(rgb)}@` : match;
    });
}

function version() {
    const [, stdout] = GLib.spawn_command_line_sync('gnome-shell --version');
    return new TextDecoder().decode(stdout).trim() || 'GNOME Shell';
}

const bytes = Gio.Resource.load(RESOURCE).lookup_data('/org/gnome/shell/theme/gnome-shell-dark.css', 0);
// A theme theme-my-gnome-login-screen rebuilt carries its own rules after its marker: GNOME's own come before it.
const installed = new TextDecoder().decode(bytes.get_data());
const markers = ['/* >>> theme-my-gnome login >>> */', '/* >>> chameleon login >>> */'].map(marker => installed.indexOf(`\n${marker}\n`)).filter(index => index >= 0);
const css = installed.slice(0, markers.length > 0 ? Math.min(...markers) : installed.length).replace(/\/\*[\s\S]*?\*\//g, '');
const rules = [];
for (const [, selectorText, body] of css.matchAll(/([^{}@]+)\{([^{}]*)\}/g)) {
    const selectors = selectorText.split(',').map(selector => selector.trim().split(/\s+/).join(' ')).filter(selector => !SKIP.test(selector));
    const declarations = body.split(';').filter(text => text.includes(':')).map(text => {
        const index = text.indexOf(':');
        return [text.slice(0, index).trim(), text.slice(index + 1).trim()];
    }).filter(([property]) => COLOR_PROPERTIES.has(property)).map(([property, value]) => [property, recolor(property, value)]);
    if (selectors.length === 0 || declarations.length === 0)
        continue;
    // GNOME Shell weighs a rule with several selectors below what its selectors would weigh alone: one rule each.
    for (const selector of selectors) {
        // The stage gives every label its text color, dialogs' among them; nothing else of it is the scheme's.
        const kept = declarations.filter(([property]) => (selector !== 'stage' || property === 'color') &&
            !(OWN_BACKGROUND.has(selector) && property.startsWith('background')));
        if (kept.length > 0)
            rules.push(`${selector} {\n  ${kept.map(([property, value]) => `${property}: ${value};`).join('\n  ')} }`);
    }
}
const header = `/* GNOME Shell's colors for its menus, dialogs, notifications, popups and widgets, from its dark style, with GNOME's
   own selectors so its cascade is kept whole. Each gray is replaced by its place between the color scheme's background
   (0) and text (1), which Theme My GNOME fills in. Built by tools/shell_template.js from ${version()}. */`;
GLib.file_set_contents(OUTPUT, `${header}\n\n${rules.join('\n\n')}\n`);
print(`${rules.length} rules written to ${OUTPUT}`);
