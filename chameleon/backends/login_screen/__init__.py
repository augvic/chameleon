import hashlib
import shutil
from pathlib import Path

from ...catalog import IconThemes
from ...configuration import Configuration
from ...environment import IniEditor, ManagedBlock, PrivilegedInstaller
from ...errors import SafeError
from ...models import Appearance, DisplayManager, LoginScreenChanges, ToolkitChoices
from ...palette import AccentStylesheet, ColorMath
from ..kde_scheme_writer.color_scheme_composer import ColorSchemeComposer
from .gdm_greeter import GdmGreeter
from .greeter import Greeter
from .lightdm_greeter import LightdmGreeter
from .regreet_greeter import RegreetGreeter
from .sddm_greeter import SddmGreeter
from .system_cursor_theme import SystemCursorTheme

# Where each greeter reads its background from: config section and key.
GREETER_KEYS: dict[str, tuple[str, str]] = {
    "sddm": ("General", "background"),
    "lightdm-gtk-greeter": ("greeter", "background"),
    "lightdm-slick-greeter": ("Greeter", "background"),
    "regreet": ("background", "path"),
}


class LoginScreen:
    """Gives the login screen the user's background, cursor and accent color, as far as its display manager allows.
    Its files belong to root, so everything is installed with one administrator prompt, and only when something the
    login screen shows actually changes."""

    key = "login_screen"
    label = "Login screen"
    description = "The display manager's background, cursor and accent color (GDM, SDDM, LightDM or greetd with ReGreet), installed with administrator rights."

    def __init__(
        self,
        configuration: Configuration,
        display_manager: DisplayManager,
        ini_editor: IniEditor,
        managed_block: ManagedBlock,
        installer: PrivilegedInstaller,
        icon_themes: IconThemes,
        color_math: ColorMath,
        accent_stylesheet: AccentStylesheet,
        scheme_composer: ColorSchemeComposer,
    ) -> None:
        self.configuration = configuration
        self.display_manager = display_manager
        self.ini_editor = ini_editor
        self.managed_block = managed_block
        self.installer = installer
        self.state_file = configuration.application_data / "login-screen.sha256"
        self.staging = configuration.application_data / "staging"
        self.cursor_theme = SystemCursorTheme(configuration, icon_themes)
        self.greeter = self.greeter_for(configuration, display_manager, color_math, accent_stylesheet, scheme_composer)

    def greeter_for(
        self,
        configuration: Configuration,
        display_manager: DisplayManager,
        color_math: ColorMath,
        accent_stylesheet: AccentStylesheet,
        scheme_composer: ColorSchemeComposer,
    ) -> Greeter | None:
        if not display_manager.supports_appearance:
            return None
        if display_manager.key == "gdm":
            return GdmGreeter(configuration, color_math)
        if display_manager.key == "sddm":
            return SddmGreeter(configuration, display_manager, scheme_composer)
        if display_manager.key == "lightdm":
            return LightdmGreeter(display_manager, accent_stylesheet)
        if display_manager.greeter == "regreet":
            return RegreetGreeter(configuration, display_manager, accent_stylesheet)
        return None

    def is_available(self) -> bool:
        return self.display_manager.supports_background or self.greeter is not None

    def managed_files(self) -> list[Path]:
        return []

    def snapshot_settings(self) -> dict[str, str]:
        return {}

    def restore_settings(self, values: dict[str, str]) -> None:
        return None

    def apply(self, appearance: Appearance, toolkits: ToolkitChoices) -> None:
        changes = LoginScreenChanges()
        self.add_background(changes, appearance)
        if self.greeter is not None:
            self.greeter.add(changes, appearance)
            self.cursor_theme.add(changes, appearance.cursors.theme)
        if changes.is_empty():
            return
        if self.staging.exists():
            shutil.rmtree(self.staging)
        self.staging.mkdir(parents=True)
        staged = self.stage(changes)
        fingerprint = self.fingerprint(changes, staged)
        if self.state_file.is_file() and self.state_file.read_text(encoding="utf-8").strip() == fingerprint:
            return
        self.installer.install(
            [(source, target) for target, source in staged.items()],
            owners=changes.owners,
            folders=[(source, target) for target, source in changes.folders.items()],
            commands=changes.commands,
        )
        self.state_file.write_text(fingerprint, encoding="utf-8")

    def add_background(self, changes: LoginScreenChanges, appearance: Appearance) -> None:
        image = appearance.wallpaper.login_screen or appearance.wallpaper.desktop
        if not self.display_manager.supports_background or not image:
            return
        source = Path(image)
        if not source.is_file():
            raise SafeError(f"The login screen image {source.name} no longer exists.")
        target_image = self.configuration.system_root / "usr/share/backgrounds/chameleon" / f"login{source.suffix.lower()}"
        changes.copies[target_image] = source
        section, key = GREETER_KEYS["sddm" if self.display_manager.key == "sddm" else self.display_manager.greeter]
        value = f'"{target_image}"' if self.display_manager.greeter == "regreet" else str(target_image)
        changes.set(self.config_path(), section, {key: value})

    def config_path(self) -> Path:
        if self.display_manager.config_path is None:
            raise SafeError("The login screen configuration file could not be found.")
        return self.display_manager.config_path

    def stage(self, changes: LoginScreenChanges) -> dict[Path, Path]:
        """Builds every file to install in the staging folder: edited ones from their current contents, so only
        Chameleon's lines change. Returns target and staged source."""
        staged: dict[Path, Path] = {}
        for target, source in changes.copies.items():
            staged[target] = self.staged_path(staged, target)
            shutil.copy2(source, staged[target])
        for target, sections in changes.settings.items():
            staged[target] = self.copy_current(staged, target)
            for section, values in sections.items():
                self.ini_editor.update(staged[target], section, dict(values))
        for target, block in changes.stylesheet_blocks.items():
            staged[target] = self.copy_current(staged, target)
            self.managed_block.write(staged[target], block, "/*", " */")
        for target, text in changes.files.items():
            staged[target] = self.staged_path(staged, target)
            staged[target].write_text(text, encoding="utf-8")
        return staged

    def staged_path(self, staged: dict[Path, Path], target: Path) -> Path:
        return self.staging / f"{len(staged)}-{target.name}"

    def copy_current(self, staged: dict[Path, Path], target: Path) -> Path:
        path = self.staged_path(staged, target)
        path.write_text(target.read_text(encoding="utf-8", errors="replace") if target.is_file() else "", encoding="utf-8")
        return path

    def fingerprint(self, changes: LoginScreenChanges, staged: dict[Path, Path]) -> str:
        digest = hashlib.sha256(f"{self.display_manager.key}:{self.display_manager.greeter}".encode())
        for target in sorted(staged):
            digest.update(f"\0{target}\0".encode())
            digest.update(staged[target].read_bytes())
        for target in sorted(changes.folders):
            digest.update(f"\0{target}<{changes.folders[target]}".encode())
        for command in changes.commands:
            digest.update(f"\0{' '.join(command)}".encode())
        return digest.hexdigest()
