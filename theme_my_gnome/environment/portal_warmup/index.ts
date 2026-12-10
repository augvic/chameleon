import type { Configuration } from '../../configuration/index.js';
import type { IniEditor } from '../ini_editor/index.js';
import type { SessionMessages } from '../session_bus/index.js';

const FILE_CHOOSER = 'org.freedesktop.impl.portal.FileChooser';

/**
 * Starts the desktop portal, and the backend that draws file dialogs, when the session starts. Both are started on
 * the first request otherwise, and an app that asks early (Chromium and Electron apps check when they open) finds
 * them still starting and draws its own GTK dialog, the first time only.
 */
export class PortalWarmup {
    constructor(
        private readonly configuration: Configuration,
        private readonly iniEditor: IniEditor,
        private readonly sessionBus: SessionMessages,
    ) {}

    warm(): void {
        this.sessionBus.startService('org.freedesktop.portal.Desktop');
        const backend = this.dialogBackend();
        if (backend)
            this.sessionBus.startService(`org.freedesktop.impl.portal.desktop.${backend}`);
    }

    /** The backend portals.conf gives file dialogs: its own line, or the default. */
    dialogBackend(): string {
        const preferred = this.iniEditor.read(this.configuration.join(this.configuration.configHome, 'xdg-desktop-portal', 'portals.conf'))['preferred'] ?? {};
        const backend = (preferred[FILE_CHOOSER] || preferred['default'] || '').split(';')[0]!.trim();
        return /^[a-z0-9-]+$/.test(backend) ? backend : '';
    }
}
