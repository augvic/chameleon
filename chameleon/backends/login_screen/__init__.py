import hashlib
import shutil
from pathlib import Path

from ...configuration import Configuration
from ...environment import IniEditor, PrivilegedInstaller
from ...errors import SafeError
from ...models import Appearance, DisplayManager, ToolkitChoices

# Where each greeter reads its background from: config section and key.
GREETER_KEYS: dict[str, tuple[str, str]] = {
    "sddm": ("General", "background"),
    "lightdm-gtk-greeter": ("greeter", "background"),
    "lightdm-slick-greeter": ("Greeter", "background"),
    "regreet": ("background", "path"),
}


class LoginScreen:
    """Sets the login screen background on display managers that support one. Their files belong to root, so the
    image and config are installed with one administrator prompt, and only when the login image actually changes."""

    key = "login_screen"
    label = "Login screen"
    description = "The display manager's background (SDDM, LightDM or greetd with ReGreet), installed with administrator rights."

    def __init__(self, configuration: Configuration, display_manager: DisplayManager, ini_editor: IniEditor, installer: PrivilegedInstaller) -> None:
        self.configuration = configuration
        self.display_manager = display_manager
        self.ini_editor = ini_editor
        self.installer = installer
        self.state_file = configuration.application_data / "login-screen.sha256"
        self.staging = configuration.application_data / "staging"

    def is_available(self) -> bool:
        return self.display_manager.supports_background

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        image = appearance.wallpaper.login_screen or appearance.wallpaper.desktop
        if not image:
            return
        source = Path(image)
        if not source.is_file():
            raise SafeError(f"The login screen image {source.name} no longer exists.")
        fingerprint = self.fingerprint(source)
        if self.state_file.is_file() and self.state_file.read_text(encoding="utf-8").strip() == fingerprint:
            return
        target_image = self.configuration.system_root / "usr/share/backgrounds/chameleon" / f"login{source.suffix.lower()}"
        staged_config = self.stage_config(target_image)
        staged_image = self.staging / target_image.name
        shutil.copy2(source, staged_image)
        self.installer.install([(staged_image, target_image), (staged_config, self.config_path())])
        self.state_file.write_text(fingerprint, encoding="utf-8")

    def fingerprint(self, source: Path) -> str:
        digest = hashlib.sha256(source.read_bytes())
        digest.update(f"{self.display_manager.key}:{self.display_manager.greeter}".encode())
        return digest.hexdigest()

    def config_path(self) -> Path:
        if self.display_manager.config_path is None:
            raise SafeError("The login screen configuration file could not be found.")
        return self.display_manager.config_path

    def stage_config(self, target_image: Path) -> Path:
        """The new config is built here from the current one, so only the background line changes."""
        config_path = self.config_path()
        section, key = GREETER_KEYS["sddm" if self.display_manager.key == "sddm" else self.display_manager.greeter]
        self.staging.mkdir(parents=True, exist_ok=True)
        staged = self.staging / config_path.name
        staged.write_text(config_path.read_text(encoding="utf-8", errors="replace") if config_path.is_file() else "", encoding="utf-8")
        value = f'"{target_image}"' if self.display_manager.greeter == "regreet" else str(target_image)
        self.ini_editor.update(staged, section, {key: value})
        return staged
