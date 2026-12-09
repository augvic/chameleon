import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import System from 'system';

import { ApplyAppearance, CreateBackup, FolderThemeBuilder, ListBackups, ListProfiles, LoadProfile, UpdateLoginScreen } from './actions/index.js';
import * as backends from './backends/index.js';
import type { Backend, ShellStyles } from './backends/index.js';
import * as catalogs from './catalog/index.js';
import { Configuration } from './configuration/index.js';
import * as environment from './environment/index.js';
import type { WorkerReplies, WorkerRequest } from './environment/index.js';
import { FontFormatter } from './formatting/index.js';
import { Logger } from './logger/index.js';
import { Appearances } from './models/index.js';
import type { BackendResult } from './models/index.js';
import { AccentStylesheet, BorderGradient, ColorMath, CustomSchemeBuilder, QtPaletteBuilder, ShellBlurStyle, SvgRecolorer } from './palette/index.js';
import { Preferences } from './preferences/index.js';
import { AppearanceCodec, CustomSchemeCodec } from './serialization/index.js';
import { Synchronization } from './synchronization/index.js';

/** Where the Shell is told to load the stylesheet: the worker cannot reach GNOME Shell's theme itself. */
class RecordedShellStyles implements ShellStyles {
    requested: string | null = null;

    load(path: string): void {
        this.requested = path;
    }

    clear(): void {
        this.requested = '';
    }
}

/**
 * Composition root of the worker: a separate gjs process GNOME Shell starts for each request, building every target
 * once and answering with one line of JSON on stdout.
 */
function compose() {
    const directory = GLib.path_get_dirname(GLib.filename_from_uri(import.meta.url)[0]);
    const configuration = new Configuration(Object.fromEntries(GLib.listenv().map(key => [key, GLib.getenv(key) ?? ''])));
    const logger = new Logger('theme-my-gnome-worker');
    const files = new environment.FileSystem();
    const ini = new environment.IniEditor(files);
    const block = new environment.ManagedBlock(files);
    const runner = new environment.SubprocessRunner();
    const bus = new environment.SessionBus();
    const gsettings = new environment.GSettings();
    const schemaSource = Gio.SettingsSchemaSource.new_from_directory(`${directory}/schemas`, Gio.SettingsSchemaSource.get_default(), false);
    const preferences = new Preferences(new Gio.Settings({ settings_schema: schemaSource.lookup('org.gnome.shell.extensions.theme-my-gnome', false)! }));
    const tilingSettings = new environment.ExtensionSettings([configuration.dataHome, ...configuration.dataDirs], 'tiling-my-gnome@augvic', 'org.gnome.shell.extensions.tiling-my-gnome', files);

    const math = new ColorMath();
    const gradient = new BorderGradient();
    const appearances = new Appearances();
    const codec = new AppearanceCodec(math, gradient, appearances);
    const schemeBuilder = new CustomSchemeBuilder(math);
    const accents = new AccentStylesheet(math);
    const fonts = new FontFormatter();

    const sorting = new catalogs.Sorting();
    const directories = new catalogs.ThemeDirectories(configuration, files);
    const iconThemes = new catalogs.IconThemes(directories, files, ini, sorting);
    const families = new catalogs.IconFamilies(iconThemes, directories, files, sorting);
    const gtkThemes = new catalogs.GtkThemes(directories, files, sorting);
    const kvantumThemes = new catalogs.KvantumThemes(configuration, files, sorting);
    const kdeSchemes = new catalogs.KdeColorSchemes(configuration, files, sorting);
    const customSchemes = new catalogs.CustomSchemes(configuration, files, new CustomSchemeCodec(math), sorting);
    const colorSchemes = new catalogs.ColorSchemes(kdeSchemes, kvantumThemes, customSchemes, math, schemeBuilder);
    const synchronization = new Synchronization(
        new catalogs.QtStyles(files), new catalogs.QtPlatformThemes(files, new environment.Programs()), kvantumThemes, colorSchemes, schemeBuilder, families, gtkThemes);

    const shellStyles = new RecordedShellStyles();
    const loginScreen = new backends.LoginScreen(
        configuration, new environment.DisplayManagerDetector(configuration.systemRoot, files).detect(),
        new environment.LoginScreenHelper(runner, files, configuration.systemRoot, `${directory}/environment/login_screen_helper/theme-my-gnome-login-screen.sh`),
        preferences, iconThemes, math, fonts, runner, files);
    const all: Backend[] = [
        new backends.GtkSchemeTheme(configuration, gtkThemes, schemeBuilder, accents, files),
        new backends.GnomeSettings(gsettings, fonts, math),
        new backends.GnomeShellTheme(configuration, `${directory}/backends/gnome_shell_theme/overview.css.in`, math, files, shellStyles),
        new backends.Gtk2(configuration, gtkThemes, fonts, files),
        new backends.Gtk3(configuration, ini, block, fonts, accents, schemeBuilder),
        new backends.Gtk4(configuration, gtkThemes, ini, block, fonts, accents, schemeBuilder, files),
        new backends.QtCt(5, configuration, ini, fonts, new QtPaletteBuilder(math), files),
        new backends.QtCt(6, configuration, ini, fonts, new QtPaletteBuilder(math), files),
        new backends.KvantumSchemeTheme(configuration, kvantumThemes, schemeBuilder, math, files),
        new backends.Kvantum(configuration, ini),
        new backends.KdeApplications(configuration, ini, fonts, new backends.KdeSchemeWriter(configuration, kdeSchemes, ini, math, files), bus, files),
        new backends.CursorFallback(configuration, ini),
        new backends.SessionEnvironment(configuration, files, bus),
        new backends.Fontconfig(configuration, fonts, files, new environment.ProcessLauncher()),
        new backends.XdgPortal(configuration, new catalogs.PortalBackends(configuration, files, sorting), files, bus),
        new backends.Wallpaper(gsettings),
        new backends.AppFonts(configuration, block, fonts),
        new backends.TilingMyGnome(tilingSettings, gradient),
        loginScreen,
    ];
    const createBackup = new CreateBackup(configuration, all, files);
    return {
        codec, synchronization, shellStyles, logger, blurStyle: new ShellBlurStyle(math),
        applyAppearance: new ApplyAppearance(all, synchronization, new FolderThemeBuilder(configuration, iconThemes, new SvgRecolorer(math), runner, files),
            createBackup, new ListBackups(configuration, files), appearances, logger),
        updateLoginScreen: new UpdateLoginScreen(loginScreen, synchronization, logger),
        listProfiles: new ListProfiles(configuration, files),
        loadProfile: new LoadProfile(codec, files),
    };
}

type Root = ReturnType<typeof compose>;

const outcome = (result: BackendResult) => ({ target: result.target, label: result.label, succeeded: result.succeeded, message: result.message });

function answer(root: Root, request: WorkerRequest): WorkerReplies[WorkerRequest['command']] {
    switch (request.command) {
    case 'describe':
        return {
            profiles: root.listProfiles.execute().flatMap(entry => {
                try {
                    const appearance = root.loadProfile.execute(entry);
                    const toolkits = root.synchronization.toolkits(appearance);
                    return [{
                        path: entry.path, name: entry.name, wallpaper: appearance.wallpaper.desktop, accent: appearance.colors.accent,
                        scheme: toolkits.palette?.name ?? toolkits.kdeColorScheme, dark: toolkits.gtkDark,
                        look: JSON.stringify([appearance.themes.colorScheme, appearance.icons.theme, appearance.colors.accent.toLowerCase(), toolkits.gtkSchemeTheme, toolkits.kvantumTheme]),
                    }];
                } catch (error) {
                    root.logger.warn(`Skipping unreadable profile ${entry.path}: ${error instanceof Error ? error.message : String(error)}`);
                    return [];
                }
            }),
        };
    case 'apply': {
        const appearance = root.codec.loads(request.profile);
        const report = root.applyAppearance.execute(appearance, new Set(request.skipping));
        return {
            results: report.results.map(outcome), backupIdentifier: report.backupIdentifier, shellStylesheet: root.shellStyles.requested,
            shellBlur: root.blurStyle.look(root.synchronization.toolkits(appearance).palette),
        };
    }
    case 'login-screen-needs-password':
        return { needsPassword: root.updateLoginScreen.needsPassword(root.codec.loads(request.profile)) };
    case 'update-login-screen':
        return { result: outcome(root.updateLoginScreen.execute(root.codec.loads(request.profile))) };
    }
}

try {
    const request = JSON.parse(System.programArgs[0] ?? '') as WorkerRequest;
    print(JSON.stringify({ ok: true, value: answer(compose(), request) }));
} catch (error) {
    printerr(error instanceof Error ? `${error.message}\n${error.stack ?? ''}` : String(error));
    print(JSON.stringify({ ok: false, error: error instanceof Error ? error.message : String(error) }));
}
