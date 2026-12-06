from pathlib import Path

from ...configuration import Configuration

GENERATED_PREFIX = "Chameleon"


class KdeColorSchemes:
    """Installed KDE color schemes (.colors files)."""

    def __init__(self, configuration: Configuration) -> None:
        self.configuration = configuration

    def roots(self) -> list[Path]:
        roots = [self.configuration.data_home / "color-schemes"]
        return roots + [directory / "color-schemes" for directory in self.configuration.data_dirs]

    def available(self) -> list[str]:
        names: set[str] = set()
        for root in self.roots():
            if root.is_dir():
                names.update(path.stem for path in root.glob("*.colors") if not path.stem.startswith(GENERATED_PREFIX))
        return sorted(names, key=str.lower)

    def read(self, name: str) -> dict[str, dict[str, str]]:
        path = self.find(name)
        sections: dict[str, dict[str, str]] = {}
        if path is None:
            return sections
        current = ""
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                current = stripped[1:-1]
            elif "=" in stripped and not stripped.startswith("#"):
                key, value = stripped.split("=", 1)
                sections.setdefault(current, {})[key.strip()] = value.strip()
        return sections

    def is_dark(self, name: str) -> bool:
        background = self.read(name).get("Colors:Window", {}).get("BackgroundNormal", "")
        channels = [int(channel) for channel in background.split(",")[:3] if channel.strip().isdigit()]
        if len(channels) != 3:
            return "dark" in name.lower()
        return 0.299 * channels[0] + 0.587 * channels[1] + 0.114 * channels[2] < 128

    def find(self, name: str) -> Path | None:
        return next((root / f"{name}.colors" for root in self.roots() if (root / f"{name}.colors").is_file()), None)
