from ..command_runner import CommandRunner


class GSettings:
    def __init__(self, command_runner: CommandRunner) -> None:
        self.command_runner = command_runner
        self.known_keys: dict[str, set[str]] = {}

    def is_available(self) -> bool:
        return self.command_runner.exists("gsettings")

    def has_key(self, schema: str, key: str) -> bool:
        if schema not in self.known_keys:
            result = self.command_runner.run(["gsettings", "list-keys", schema])
            self.known_keys[schema] = set(result.stdout.split()) if result.succeeded else set()
        return key in self.known_keys[schema]

    def get(self, schema: str, key: str) -> str | None:
        if not self.has_key(schema, key):
            return None
        result = self.command_runner.run(["gsettings", "get", schema, key])
        return result.stdout.strip() if result.succeeded else None

    def get_string(self, schema: str, key: str) -> str | None:
        raw = self.get(schema, key)
        if raw is None:
            return None
        return raw.strip("'\"")

    def set_raw(self, schema: str, key: str, serialized_value: str) -> bool:
        if not self.has_key(schema, key):
            return False
        return self.command_runner.run(["gsettings", "set", schema, key, serialized_value]).succeeded

    def set_string(self, schema: str, key: str, value: str) -> bool:
        return self.set_raw(schema, key, "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'")

    def set_number(self, schema: str, key: str, value: float) -> bool:
        return self.set_raw(schema, key, str(value))
