import configparser
from pathlib import Path

from ...models import DisplayManager

LABELS: dict[str, str] = {
    "gdm": "GDM (GNOME)",
    "sddm": "SDDM",
    "lightdm": "LightDM",
    "greetd": "greetd",
    "ly": "Ly",
    "lxdm": "LXDM",
    "plasmalogin": "Plasma Login",
}
GDM_REASON = (
    "GDM draws the login screen with the GNOME Shell theme compiled into system files. Changing its background means "
    "rewriting them as root, and every GNOME update puts them back, so Chameleon leaves it alone."
)


class DisplayManagerDetector:
    def __init__(self, root: Path) -> None:
        self.root = root

    def detect(self) -> DisplayManager:
        key = self.service_name()
        if key == "sddm":
            return self.sddm()
        if key == "lightdm":
            return self.lightdm()
        if key == "greetd":
            return self.greetd()
        label = LABELS.get(key, key or "Unknown")
        if key == "gdm":
            return DisplayManager(key, label, "gnome-shell", False, GDM_REASON)
        if not key:
            return DisplayManager("", "Not detected", "", False, "No login screen service was found.")
        return DisplayManager(key, label, "", False, f"Chameleon does not know how to set the {label} background.")

    def service_name(self) -> str:
        link = self.root / "etc/systemd/system/display-manager.service"
        if not link.is_symlink():
            return ""
        try:
            return link.readlink().name.removesuffix(".service")
        except OSError:
            return ""

    def read_ini(self, *paths: Path) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.optionxform = str  # type: ignore[assignment, method-assign]
        for path in paths:
            try:
                parser.read(path, encoding="utf-8")
            except (configparser.Error, UnicodeDecodeError):
                continue
        return parser

    def sddm(self) -> DisplayManager:
        directories = [self.root / "usr/lib/sddm/sddm.conf.d", self.root / "etc/sddm.conf.d"]
        files = [path for directory in directories if directory.is_dir() for path in sorted(directory.glob("*.conf"))]
        parser = self.read_ini(*files, self.root / "etc/sddm.conf")
        theme = parser.get("Theme", "Current", fallback="").strip()
        if not theme:
            return DisplayManager("sddm", "SDDM", "", False, "SDDM is using its built-in theme, which has no background setting.")
        theme_directory = self.root / "usr/share/sddm/themes" / theme
        if not (theme_directory / "theme.conf").is_file():
            return DisplayManager("sddm", "SDDM", theme, False, f"The SDDM theme “{theme}” has no theme.conf with a background setting.")
        return DisplayManager("sddm", "SDDM", theme, True, config_path=theme_directory / "theme.conf.user")

    def lightdm(self) -> DisplayManager:
        parser = self.read_ini(self.root / "etc/lightdm/lightdm.conf")
        greeter = parser.get("Seat:*", "greeter-session", fallback="").strip() or "lightdm-gtk-greeter"
        if greeter == "lightdm-gtk-greeter":
            return DisplayManager("lightdm", "LightDM (GTK greeter)", greeter, True, config_path=self.root / "etc/lightdm/lightdm-gtk-greeter.conf")
        if greeter == "lightdm-slick-greeter":
            return DisplayManager("lightdm", "LightDM (Slick greeter)", greeter, True, config_path=self.root / "etc/lightdm/slick-greeter.conf")
        return DisplayManager("lightdm", f"LightDM ({greeter})", greeter, False, f"Chameleon does not know how to set the {greeter} background.")

    def greetd(self) -> DisplayManager:
        config = self.root / "etc/greetd/config.toml"
        command = config.read_text(encoding="utf-8", errors="replace") if config.is_file() else ""
        if "regreet" in command:
            return DisplayManager("greetd", "greetd (ReGreet)", "regreet", True, config_path=self.root / "etc/greetd/regreet.toml")
        greeter = next((name for name in ("tuigreet", "gtkgreet", "wlgreet", "qtgreet") if name in command), "unknown greeter")
        return DisplayManager("greetd", f"greetd ({greeter})", greeter, False, f"The {greeter} greeter has no background Chameleon can set.")
