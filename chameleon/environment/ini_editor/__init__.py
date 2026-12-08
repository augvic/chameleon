from pathlib import Path
from tempfile import NamedTemporaryFile


class IniEditor:
    """Line-based INI editing that keeps comments, ordering and unknown keys untouched."""

    def read(self, path: Path) -> dict[str, dict[str, str]]:
        sections: dict[str, dict[str, str]] = {}
        if not path.is_file():
            return sections
        current = ""
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if self.is_header(stripped):
                current = stripped[1:-1]
                sections.setdefault(current, {})
            elif self.is_entry(stripped):
                key, value = stripped.split("=", 1)
                sections.setdefault(current, {})[key.strip()] = value.strip()
        return sections

    def update(self, path: Path, section: str, values: dict[str, str | None]) -> None:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []
        output = self.update_lines(lines, section, values)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(output).rstrip("\n") + "\n", encoding="utf-8")

    def update_sections(self, path: Path, sections: dict[str, dict[str, str | None]]) -> None:
        path = path.resolve()
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        lines = text.splitlines()
        for section, values in sections.items():
            lines = self.update_lines(lines, section, values)
        output = "\n".join(lines).rstrip("\n") + "\n"
        if output != text:
            self.write_atomically(path, output)

    def write_atomically(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            try:
                handle.write(text)
                handle.close()
                if path.is_file():
                    temporary.chmod(path.stat().st_mode & 0o777)
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)

    def update_lines(self, lines: list[str], section: str, values: dict[str, str | None]) -> list[str]:
        pending = dict(values)
        output: list[str] = []
        current = ""
        for line in lines:
            stripped = line.strip()
            if self.is_header(stripped):
                if current == section:
                    self.append_pending(output, pending)
                current = stripped[1:-1]
            elif current == section and self.is_entry(stripped):
                key = stripped.split("=", 1)[0].strip()
                if key in pending:
                    replacement = pending.pop(key)
                    if replacement is not None:
                        output.append(f"{key}={replacement}")
                    continue
            output.append(line)
        if current == section:
            self.append_pending(output, pending)
        if any(value is not None for value in pending.values()):
            if output and output[-1].strip():
                output.append("")
            output.append(f"[{section}]")
            self.append_pending(output, pending)
        return output

    def is_header(self, stripped: str) -> bool:
        return stripped.startswith("[") and stripped.endswith("]")

    def is_entry(self, stripped: str) -> bool:
        return "=" in stripped and not stripped.startswith(("#", ";"))

    def append_pending(self, output: list[str], pending: dict[str, str | None]) -> None:
        insert_at = len(output)
        while insert_at > 0 and not output[insert_at - 1].strip():
            insert_at -= 1
        additions = [f"{key}={value}" for key, value in pending.items() if value is not None]
        output[insert_at:insert_at] = additions
        pending.clear()
