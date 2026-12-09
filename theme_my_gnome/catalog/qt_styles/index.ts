import type { FileSystem } from '../../environment/index.js';

export const QT_STYLE_PLUGIN_DIRECTORIES = ['/usr/lib/qt6/plugins/styles', '/usr/lib64/qt6/plugins/styles', '/usr/lib/x86_64-linux-gnu/qt6/plugins/styles'];

/** The widget style Qt apps get: Breeze when the system has it, since KDE apps are designed for it, else Fusion. */
export class QtStyles {
    constructor(private readonly fileSystem: FileSystem, private readonly pluginDirectories: readonly string[] = QT_STYLE_PLUGIN_DIRECTORIES) {}

    preferred(): string {
        const hasBreeze = this.pluginDirectories.some(directory =>
            this.fileSystem.list(directory).some(file => file.endsWith('.so') && file.toLowerCase().includes('breeze')));
        return hasBreeze ? 'Breeze' : 'Fusion';
    }
}
