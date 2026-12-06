from pathlib import Path

from ...configuration import Configuration
from ...models import Desktop, PortalBackend

KNOWN_INTERFACES: tuple[str, ...] = (
    "org.freedesktop.impl.portal.FileChooser",
    "org.freedesktop.impl.portal.AppChooser",
    "org.freedesktop.impl.portal.Screenshot",
    "org.freedesktop.impl.portal.ScreenCast",
    "org.freedesktop.impl.portal.RemoteDesktop",
    "org.freedesktop.impl.portal.Print",
    "org.freedesktop.impl.portal.Notification",
    "org.freedesktop.impl.portal.Inhibit",
    "org.freedesktop.impl.portal.Access",
    "org.freedesktop.impl.portal.Account",
    "org.freedesktop.impl.portal.Email",
    "org.freedesktop.impl.portal.Wallpaper",
    "org.freedesktop.impl.portal.Secret",
    "org.freedesktop.impl.portal.GlobalShortcuts",
    "org.freedesktop.impl.portal.Background",
)


FILE_CHOOSER = "org.freedesktop.impl.portal.FileChooser"
DESKTOP_LABELS: dict[str, str] = {
    "gnome": "GNOME (GTK)",
    "gtk": "GTK",
    "kde": "KDE Plasma (Qt)",
    "lxqt": "LXQt (Qt)",
    "xapp": "Xapp (Cinnamon, MATE, Xfce)",
    "cosmic": "COSMIC",
    "pantheon": "Pantheon (elementary)",
    "deepin": "Deepin",
    "budgie": "Budgie",
    "wlr": "wlroots",
    "hyprland": "Hyprland",
    "gnome-keyring": "GNOME Keyring",
    "kwallet": "KWallet",
    "plasmanotify": "Plasma notifications",
    "darkman": "Darkman",
}
# Answered by Chameleon itself so apps follow the color scheme chosen on the Themes page.
APPEARANCE_INTERFACES = frozenset({"org.freedesktop.impl.portal.Settings"})


class PortalBackends:
    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def share_roots(self) -> list[Path]:
        roots = [directory / "xdg-desktop-portal" for directory in self.configuration.data_dirs]
        return [root for root in roots if root.is_dir()]

    def available(self) -> list[PortalBackend]:
        backends: dict[str, PortalBackend] = {}
        for root in self.share_roots():
            for portal_file in sorted((root / "portals").glob("*.portal")):
                if portal_file.stem not in backends:
                    backends[portal_file.stem] = self.parse(portal_file)
        return list(backends.values())

    def parse(self, portal_file: Path) -> PortalBackend:
        interfaces: tuple[str, ...] = ()
        use_in: tuple[str, ...] = ()
        for line in portal_file.read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, value = line.partition("=")
            items = tuple(item.strip() for item in value.split(";") if item.strip())
            if key.strip() == "Interfaces":
                interfaces = items
            elif key.strip() == "UseIn":
                use_in = items
        return PortalBackend(portal_file.stem, interfaces, use_in)

    def label(self, name: str) -> str:
        return DESKTOP_LABELS.get(name, name.replace("-", " ").title())

    def dialog_providers(self) -> list[PortalBackend]:
        """Backends that draw dialogs: the only sensible defaults. Helpers like keyrings stay per-interface, and the
        plain GTK backend is hidden when GNOME's is there, since GNOME's already draws its dialogs with GTK."""
        providers = [backend for backend in self.available() if FILE_CHOOSER in backend.interfaces]
        names = {backend.name for backend in providers}
        return [backend for backend in providers if not (backend.name == "gtk" and "gnome" in names)]

    def system_default_label(self, desktop: Desktop) -> str:
        names = [name for name in self.system_default(desktop).split(";") if name]
        return self.label(names[0]) if names else "none"

    def interfaces(self) -> list[str]:
        offered = {interface for backend in self.available() for interface in backend.interfaces} - APPEARANCE_INTERFACES
        ordered = [interface for interface in KNOWN_INTERFACES if interface in offered]
        return ordered + sorted(offered - set(ordered))

    def system_default(self, desktop: Desktop) -> str:
        for root in self.share_roots():
            for name in desktop.identifiers:
                config = root / f"{name}-portals.conf"
                if config.is_file():
                    for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
                        key, _, value = line.partition("=")
                        if key.strip() == "default":
                            return value.strip()
        names = [backend.name for backend in self.available()]
        return "gtk" if "gtk" in names else (names[0] if names else "")
