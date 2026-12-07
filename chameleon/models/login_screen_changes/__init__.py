from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LoginScreenChanges:
    """Everything the login screen needs from one administrator prompt, gathered before anything is installed."""

    # Settings changed inside an existing config file, keeping everything else in it: path, section, key, value.
    settings: dict[Path, dict[str, dict[str, str]]] = field(default_factory=dict)
    # Chameleon's marked block inside a stylesheet the user may also edit.
    stylesheet_blocks: dict[Path, str] = field(default_factory=dict)
    # Files Chameleon writes whole.
    files: dict[Path, str] = field(default_factory=dict)
    # Files copied as they are, such as the background image: target, source.
    copies: dict[Path, Path] = field(default_factory=dict)
    # Folders copied into system locations, such as a cursor theme from the user's home: target, source.
    folders: dict[Path, Path] = field(default_factory=dict)
    # Targets inside a greeter's home, which must stay owned by the greeter's user: target, (user, home).
    owners: dict[Path, tuple[str, Path]] = field(default_factory=dict)
    commands: list[list[str]] = field(default_factory=list)

    def set(self, path: Path, section: str, values: dict[str, str]) -> None:
        self.settings.setdefault(path, {}).setdefault(section, {}).update(values)

    def is_empty(self) -> bool:
        return not (self.settings or self.stylesheet_blocks or self.files or self.copies or self.folders or self.commands)
