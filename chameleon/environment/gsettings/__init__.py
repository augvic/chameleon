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
        """Writes only real changes: every write makes listeners such as GNOME Shell reload, and some animate it."""
        if not self.has_key(schema, key):
            return False
        if self.get(schema, key) == serialized_value:
            return True
        return self.command_runner.run(["gsettings", "set", schema, key, serialized_value]).succeeded

    def serialize_string(self, value: str) -> str:
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"

    def set_together(self, schema: str, path: str, values: dict[str, str]) -> bool:
        """Changes several keys of one schema in a single dconf transaction, so listeners react once instead of once
        per key. Falls back to separate writes when dconf is unavailable."""
        changed = {key: self.serialize_string(value) for key, value in values.items() if self.has_key(schema, key) and self.get(schema, key) != self.serialize_string(value)}
        if not changed:
            return True
        if self.command_runner.exists("dconf"):
            document = "[/]\n" + "".join(f"{key}={value}\n" for key, value in changed.items())
            if self.command_runner.run(["dconf", "load", path], input_text=document).succeeded:
                return True
        return all(self.set_raw(schema, key, value) for key, value in changed.items())

    def set_string(self, schema: str, key: str, value: str) -> bool:
        return self.set_raw(schema, key, self.serialize_string(value))

    def set_number(self, schema: str, key: str, value: float) -> bool:
        return self.set_raw(schema, key, str(value))
