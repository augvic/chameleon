import shlex

from ...configuration import Configuration
from ...environment import Environment
from ...models import QuickSwitch
from ...preferences import Preferences
from .gnome_shortcut import GnomeShortcut
from .shortcut_notation import ShortcutNotation

REGISTRATION_KEY = "registered_shortcut"


class RegisterSwitchShortcut:
    """Binds the profile switcher shortcut as a GNOME custom shortcut, and remembers the choice."""

    def __init__(self, configuration: Configuration, environment: Environment, preferences: Preferences) -> None:
        self.configuration = configuration
        self.preferences = preferences
        self.command_runner = environment.command_runner
        self.activation_file = configuration.data_home / "dbus-1" / "services" / f"{configuration.switcher_bus_name}.service"
        self.autostart_file = configuration.config_home / "autostart" / "io.github.chameleon.switcher.desktop"
        self.notation = ShortcutNotation()
        self.gnome = GnomeShortcut(environment.gsettings)

    def execute(self, quick_switch: QuickSwitch) -> list[str]:
        """Returns the desktops the shortcut was registered in."""
        if not quick_switch.enabled:
            self.gnome.unregister()
            self.autostart_file.unlink(missing_ok=True)
            self.preferences.save_quick_switch(quick_switch)
            return []
        chord = self.notation.parse(quick_switch.shortcut)
        command = self.shortcut_command()
        self.write_activation_file()
        self.write_autostart_file()
        registered = ["GNOME"] if self.gnome.register(self.notation.gnome(chord), command) else []
        self.preferences.save_quick_switch(quick_switch)
        self.preferences.write(REGISTRATION_KEY, self.registration(quick_switch))
        return registered

    def shortcut_command(self) -> str:
        """gdbus reaches the resident switcher in milliseconds, and D-Bus starts it the first time; starting a whole
        new Chameleon is the fallback where gdbus is missing or the call fails."""
        fallback = self.configuration.shell_command("--switch-profile")
        if not self.command_runner.exists("gdbus"):
            return fallback
        call = shlex.join([
            "gdbus", "call", "--session", "--dest", self.configuration.switcher_bus_name,
            "--object-path", self.configuration.switcher_object_path, "--method", f"{self.configuration.switcher_bus_name}.Next",
        ]) + ' "${XDG_ACTIVATION_TOKEN:-}"'
        return shlex.join(["sh", "-c", f"{call} >/dev/null 2>&1 || exec {fallback}"])

    def write_activation_file(self) -> None:
        """Lets D-Bus start the switcher on demand, so it does not have to be running from login."""
        self.activation_file.parent.mkdir(parents=True, exist_ok=True)
        self.activation_file.write_text(
            f"[D-BUS Service]\nName={self.configuration.switcher_bus_name}\nExec={self.configuration.shell_command('--switcher-daemon')}\n",
            encoding="utf-8",
        )

    def write_autostart_file(self) -> None:
        """Starts the switcher with the session, so even the first press after login is instant."""
        self.autostart_file.parent.mkdir(parents=True, exist_ok=True)
        self.autostart_file.write_text(
            "[Desktop Entry]\nType=Application\nName=Chameleon profile switcher\n"
            f"Exec={self.configuration.shell_command('--switcher-daemon')}\n"
            "NoDisplay=true\nX-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=5\n",
            encoding="utf-8",
        )

    def ensure(self) -> bool:
        """Registers the saved shortcut when it was never registered, or when Chameleon now lives somewhere else
        (a new AppImage path), so the shortcut always starts this copy. Returns whether it registered."""
        quick_switch = self.preferences.quick_switch()
        if quick_switch.enabled and self.preferences.read().get(REGISTRATION_KEY) != self.registration(quick_switch):
            self.execute(quick_switch)
            return True
        return False

    def registration(self, quick_switch: QuickSwitch) -> str:
        return f"{quick_switch.shortcut}|{self.shortcut_command()}"


__all__ = ["GnomeShortcut", "RegisterSwitchShortcut", "ShortcutNotation"]
