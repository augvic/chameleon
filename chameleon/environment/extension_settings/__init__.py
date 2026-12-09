from pathlib import Path

from ..command_runner import CommandRunner


class ExtensionSettings:
    """Reads and writes the GSettings of one GNOME Shell extension. Extensions installed for the user ship their
    schemas inside their own folder, which gsettings does not search, so the folder is passed explicitly whenever the
    schemas are not installed globally. Calls without a schema use the extension's main one."""

    def __init__(self, command_runner: CommandRunner, data_directories: list[Path], uuid: str, schema: str) -> None:
        self.command_runner = command_runner
        self.data_directories = data_directories
        self.uuid = uuid
        self.schema = schema
        self.located = False
        self.arguments: list[str] | None = None

    def is_available(self) -> bool:
        return self.base_arguments() is not None

    def get(self, key: str, schema: str = "") -> str | None:
        arguments = self.base_arguments()
        if arguments is None:
            return None
        result = self.command_runner.run([*arguments, "get", schema or self.schema, key])
        return result.stdout.strip() if result.succeeded else None

    def get_string(self, key: str, schema: str = "") -> str | None:
        raw = self.get(key, schema)
        return None if raw is None else raw.strip("'\"")

    def set_raw(self, key: str, serialized_value: str, schema: str = "") -> bool:
        """Writes only real changes: every write makes the extension restyle what it draws."""
        arguments = self.base_arguments()
        if arguments is None:
            return False
        if self.get(key, schema) == serialized_value:
            return True
        return self.command_runner.run([*arguments, "set", schema or self.schema, key, serialized_value]).succeeded

    def set_string(self, key: str, value: str, schema: str = "") -> bool:
        return self.set_raw(key, "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'", schema)

    def base_arguments(self) -> list[str] | None:
        if not self.located:
            self.located = True
            self.arguments = self.locate()
        return self.arguments

    def locate(self) -> list[str] | None:
        if not self.command_runner.exists("gsettings"):
            return None
        if self.command_runner.run(["gsettings", "list-keys", self.schema]).succeeded:
            return ["gsettings"]
        for directory in self.data_directories:
            schemas = directory / "gnome-shell" / "extensions" / self.uuid / "schemas"
            if (schemas / "gschemas.compiled").is_file():
                return ["gsettings", "--schemadir", str(schemas)]
        return None
