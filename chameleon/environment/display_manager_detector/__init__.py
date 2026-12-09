from pathlib import Path

from ...models import DisplayManager

GDM_BACKGROUND_REASON = (
    "GDM draws the login screen with the GNOME Shell theme compiled into system files. Changing its background means "
    "rewriting them as root, and every GNOME update puts them back, so Chameleon leaves it alone."
)


class DisplayManagerDetector:
    """Whether the login screen is GDM, GNOME's own and the only one Chameleon dresses."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def detect(self) -> DisplayManager:
        key = self.service_name()
        if key == "gdm":
            return DisplayManager(key, "GDM (GNOME)", "gnome-shell", False, GDM_BACKGROUND_REASON, supports_appearance=True, greeter_user="gdm")
        if not key:
            return DisplayManager("", "Not detected", "", False, "No login screen service was found.")
        return DisplayManager(key, key, "", False, "Chameleon only dresses GDM, GNOME's login screen.")

    def service_name(self) -> str:
        link = self.root / "etc/systemd/system/display-manager.service"
        if not link.is_symlink():
            return ""
        try:
            return link.readlink().name.removesuffix(".service")
        except OSError:
            return ""
