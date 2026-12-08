from pathlib import Path

from ..command_runner import CommandRunner

SCHEMA = "org.gnome.shell.extensions.tiling-my-gnome"
EXTENSION_UUID = "tiling-my-gnome@augvic"


class TilingSettings:
    """Reads and writes the GSettings of the Tiling My Gnome extension. Extensions ship their schema inside their own
    folder, which gsettings does not search, so the folder is passed explicitly whenever the schema is not global."""

    def __init__(self, command_runner: CommandRunner, data_directories: list[Path]) -> None:
        self.command_runner = command_runner
        self.data_directories = data_directories
        self.located = False
        self.arguments: list[str] | None = None

    def is_available(self) -> bool:
        return self.base_arguments() is not None

    def get(self, key: str) -> str | None:
        arguments = self.base_arguments()
        if arguments is None:
            return None
        result = self.command_runner.run([*arguments, "get", SCHEMA, key])
        return result.stdout.strip() if result.succeeded else None

    def get_string(self, key: str) -> str | None:
        raw = self.get(key)
        return None if raw is None else raw.strip("'\"")

    def set_raw(self, key: str, serialized_value: str) -> bool:
        """Writes only real changes: every write makes the extension repaint every border."""
        arguments = self.base_arguments()
        if arguments is None:
            return False
        if self.get(key) == serialized_value:
            return True
        return self.command_runner.run([*arguments, "set", SCHEMA, key, serialized_value]).succeeded

    def set_string(self, key: str, value: str) -> bool:
        return self.set_raw(key, "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'")

    def base_arguments(self) -> list[str] | None:
        if not self.located:
            self.located = True
            self.arguments = self.locate()
        return self.arguments

    def locate(self) -> list[str] | None:
        if not self.command_runner.exists("gsettings"):
            return None
        if self.command_runner.run(["gsettings", "list-keys", SCHEMA]).succeeded:
            return ["gsettings"]
        for directory in self.data_directories:
            schemas = directory / "gnome-shell" / "extensions" / EXTENSION_UUID / "schemas"
            if (schemas / "gschemas.compiled").is_file():
                return ["gsettings", "--schemadir", str(schemas)]
        return None
