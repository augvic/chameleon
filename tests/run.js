// Dev-level checks of the shell-independent components, run with: make test
import System from 'system';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const project = System.programPath.replace(/\/tests\/run\.js$/, '');
const root = `${project}/build/theme_my_gnome`;
const { AccentStylesheet, BorderGradient, ColorMath, CustomSchemeBuilder, QtPaletteBuilder, SvgRecolorer } = await import(`file://${root}/palette/index.js`);
const { Appearances, CustomScheme } = await import(`file://${root}/models/index.js`);
const { AppearanceCodec, CustomSchemeCodec } = await import(`file://${root}/serialization/index.js`);
const { ProfileFormatError } = await import(`file://${root}/errors/index.js`);

let failures = 0;
let passed = 0;
function check(name, condition, detail = '') {
    if (condition) { passed++; return; }
    failures++;
    print(`FAIL ${name} ${detail}`);
}
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const near = (a, b) => Math.abs(a - b) < 1e-9;
const read = path => new TextDecoder().decode(GLib.file_get_contents(path)[1]);

// Expected results computed by Chameleon (Python), the app this extension is ported from.
const parity = JSON.parse(read(`${project}/tests/fixtures/parity.json`));

// ── ColorMath ────────────────────────────────────────────────────────────
const math = new ColorMath();
for (const [color, expected] of Object.entries(parity.hls))
    check(`hls ${color}`, math.toHls(color).every((value, index) => near(value, expected[index])), `${math.toHls(color)} vs ${expected}`);
for (const [h, l, s, expected] of parity.from_hls)
    check(`from_hls ${h},${l},${s}`, math.fromHls(h, l, s) === expected, `${math.fromHls(h, l, s)} vs ${expected}`);
for (const [a, b, ratio, expected] of parity.mix)
    check(`mix ${a} ${b} ${ratio}`, math.mix(a, b, ratio) === expected, `${math.mix(a, b, ratio)} vs ${expected}`);
for (const [color, expected] of Object.entries(parity.luminance))
    check(`luminance ${color}`, near(math.luminance(color), expected));
for (const [color, expected] of Object.entries(parity.readable))
    check(`readable ${color}`, math.readableForeground(color) === expected);
for (const [color, expected] of Object.entries(parity.nearest))
    check(`nearest accent ${color}`, math.nearestGnomeAccent(color) === expected, `${math.nearestGnomeAccent(color)} vs ${expected}`);
for (const [color, expected] of Object.entries(parity.kde))
    check(`kde ${color}`, math.toKde(color) === expected);
check('normalize drops alpha', math.normalize('#80ABCDEF') === '#abcdef');
check('invalid color', !math.isValid('red'));

// ── BorderGradient ───────────────────────────────────────────────────────
const gradient = new BorderGradient();
for (const [text, expected] of Object.entries(parity.gradients))
    check(`gradient "${text}"`, eq(gradient.parse(text), expected), JSON.stringify(gradient.parse(text)));
for (const [colors, angle, expected] of parity.formats)
    check(`format ${colors}`, gradient.format(colors, angle) === expected, gradient.format(colors, angle));

// ── Appearances and AppearanceCodec ──────────────────────────────────────
const appearances = new Appearances();
const codec = new AppearanceCodec(math, gradient, appearances);
const fresh = appearances.create();
check('roundtrip', appearances.equal(codec.loads(codec.dumps(fresh)), fresh));
check('copies are independent', (() => { const copy = appearances.copy(fresh); copy.fonts.interface.size = 20; return fresh.fonts.interface.size === 11; })());
const legacy = codec.loads(parity.legacy_profile);
check('legacy profile reads like Chameleon', eq(JSON.parse(codec.dumps(legacy)).appearance, parity.legacy_dump.appearance),
    `\n${JSON.stringify(JSON.parse(codec.dumps(legacy)).appearance)}\n${JSON.stringify(parity.legacy_dump.appearance)}`);
check('new profiles carry the new format', JSON.parse(codec.dumps(fresh)).format === 'theme-my-gnome-profile');
for (const [label, text] of [
    ['not json', '{'],
    ['other file', '{"format": "x", "version": 1, "appearance": {}}'],
    ['newer', '{"format": "theme-my-gnome-profile", "version": 9, "appearance": {}}'],
    ['bad color', '{"format": "theme-my-gnome-profile", "version": 1, "appearance": {"colors": {"accent": "red"}}}'],
    ['bad fit', '{"format": "theme-my-gnome-profile", "version": 1, "appearance": {"wallpaper": {"fit": "tiled"}}}'],
    ['huge font', '{"format": "theme-my-gnome-profile", "version": 1, "appearance": {"fonts": {"interface": {"family": "A", "size": 900}}}}'],
    ['bad border', '{"format": "theme-my-gnome-profile", "version": 1, "appearance": {"window_borders": {"focused": ["blue"]}}}'],
])
    try { codec.loads(text); check(`refuse ${label}`, false); } catch (error) { check(`refuse ${label}`, error instanceof ProfileFormatError, String(error)); }

// ── CustomScheme and CustomSchemeCodec ───────────────────────────────────
const schemes = new CustomSchemeCodec(math);
const glass = new CustomScheme('Glass', 'glass', '#10202a', '#162c38', '#0b1820', '#e6f2f5', 80, 50);
check('scheme roundtrip', schemes.loads(schemes.dumps(glass), 'glass').equals(glass));
check('scheme identity', glass.identifier === 'custom:glass' && glass.kdeName === 'Custom-glass' && glass.translucent && near(glass.alpha, 0.8));
const chameleonScheme = '{"format": "chameleon-color-scheme", "version": 1, "name": "Old", "background": "#FFF", "surface": "#eeeeee", "header": "#dddddd", "text": "#111111"}';
const old = schemes.loads(chameleonScheme, 'old');
check('Chameleon schemes stay opaque', old.opacity === 100 && old.blur === 0 && !old.translucent && old.background === '#ffffff');
const wild = schemes.loads(schemes.dumps(glass).replace('"opacity": 80', '"opacity": 5').replace('"blur": 50', '"blur": 300'), 'glass');
check('scheme limits', wild.opacity === 40 && wild.blur === 100);

// ── Palette ──────────────────────────────────────────────────────────────
const builder = new CustomSchemeBuilder(math);
for (const [slug, expected] of Object.entries(parity.schemes)) {
    const scheme = new CustomScheme(...expected.fields);
    check(`${slug} is dark`, builder.isDark(scheme) === expected.dark);
    check(`${slug} header text`, builder.headerText(scheme) === expected.header_text);
    check(`${slug} gtk3 rules`, eq(builder.gtk3Rules(scheme), expected.gtk3), `\n${builder.gtk3Rules(scheme).join('\n')}`);
    check(`${slug} gtk4 rules`, eq(builder.gtk4Rules(scheme), expected.gtk4), `\n${builder.gtk4Rules(scheme).join('\n')}`);
    check(`${slug} kde scheme`, builder.renderKde(builder.kdeSections(scheme)) === expected.kde, `\n${builder.renderKde(builder.kdeSections(scheme))}`);
}
const accents = new AccentStylesheet(math);
for (const [accent, expected] of Object.entries(parity.accents)) {
    check(`accent gtk3 ${accent}`, eq(accents.gtk3Rules(accent), expected.gtk3));
    check(`accent gtk4 ${accent}`, eq(accents.gtk4Rules(accent), expected.gtk4));
}
const qtPalettes = new QtPaletteBuilder(math);
for (const [key, expected] of Object.entries(parity.qt_palettes)) {
    const [dark, accent] = key.split(':');
    check(`qt palette ${key}`, qtPalettes.qtCtScheme(dark === 'True', accent) === expected, qtPalettes.qtCtScheme(dark === 'True', accent));
}
const recolorer = new SvgRecolorer(math);
for (const [target, expected] of Object.entries(parity.recolored))
    check(`recolor ${target}`, recolorer.recolor(parity.svg, target) === expected, recolorer.recolor(parity.svg, target));

print(`${passed} passed, ${failures} failed`);
if (failures > 0)
    System.exit(1);
