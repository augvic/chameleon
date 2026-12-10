/** GTK window shapes: client decoration, window background and libadwaita's window-radius variable. */
export class WindowCornerStylesheet {
    gtk3(radius: number): string[] {
        const rule = `border-radius: ${radius}px;`;
        return [
            `window, window.background, window.csd, window.solid-csd { ${rule} }`,
            `window > decoration, window > decoration-overlay { ${rule} }`,
        ];
    }

    gtk4(radius: number): string[] {
        const rule = `border-radius: ${radius}px;`;
        return [
            `:root { --window-radius: ${radius}px; }`,
            `window, window.background, window.csd, window.solid-csd { ${rule} }`,
            `window > decoration, window > decoration-overlay { ${rule} }`,
        ];
    }
}
