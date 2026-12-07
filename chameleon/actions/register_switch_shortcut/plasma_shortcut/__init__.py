from ....configuration import Configuration
from ....environment import CommandRunner

DESKTOP_FILE = "io.github.chameleon.switcher.desktop"


class PlasmaShortcut:
    """KDE global shortcuts launch a .desktop file listed under [services] in kglobalshortcutsrc."""

    def __init__(self, configuration: Configuration, command_runner: CommandRunner) -> None:
        self.desktop_file = configuration.data_home / "applications" / DESKTOP_FILE
        self.command_runner = command_runner

    def register(self, binding: str, command: str) -> bool:
        if not self.command_runner.exists("kwriteconfig6"):
            return False
        self.desktop_file.parent.mkdir(parents=True, exist_ok=True)
        self.desktop_file.write_text(
            "[Desktop Entry]\nType=Application\nName=Chameleon profile switcher\n"
            f"Exec={command}\nIcon=io.github.chameleon\nNoDisplay=true\n",
            encoding="utf-8",
        )
        self.write(binding)
        return True

    def unregister(self) -> None:
        if self.command_runner.exists("kwriteconfig6"):
            self.write("none")

    def write(self, binding: str) -> None:
        self.command_runner.run(
            ["kwriteconfig6", "--file", "kglobalshortcutsrc", "--group", "services", "--group", DESKTOP_FILE, "--key", "_launch", binding]
        )
