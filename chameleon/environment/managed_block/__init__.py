from pathlib import Path


class ManagedBlock:
    """Owns one marked region inside a file the user may also edit by hand."""

    def __init__(self, marker: str) -> None:
        self.marker = marker

    def write(self, path: Path, content: str, comment_prefix: str = "#", comment_suffix: str = "", at_top: bool = False) -> None:
        start = f"{comment_prefix} >>> {self.marker} >>>{comment_suffix}"
        end = f"{comment_prefix} <<< {self.marker} <<<{comment_suffix}"
        existing = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        remainder = self.strip_block(existing, start, end).strip("\n")
        block = f"{start}\n{content.rstrip()}\n{end}"
        if not remainder:
            text = block
        elif at_top:
            text = self.after_imports(remainder, block)
        else:
            text = f"{remainder}\n\n{block}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")

    def after_imports(self, remainder: str, block: str) -> str:
        """CSS ignores @import rules that come after other rules, so a top block goes below the file's own imports."""
        lines = remainder.split("\n")
        index = 0
        while index < len(lines) and (lines[index].strip().startswith("@import") or not lines[index].strip()):
            index += 1
        head = "\n".join(lines[:index]).strip("\n")
        tail = "\n".join(lines[index:]).strip("\n")
        return "\n\n".join(part for part in (head, block, tail) if part)

    def remove(self, path: Path, comment_prefix: str = "#", comment_suffix: str = "") -> None:
        if not path.is_file():
            return
        start = f"{comment_prefix} >>> {self.marker} >>>{comment_suffix}"
        end = f"{comment_prefix} <<< {self.marker} <<<{comment_suffix}"
        text = self.strip_block(path.read_text(encoding="utf-8", errors="replace"), start, end).strip("\n")
        path.write_text(text + "\n" if text else "", encoding="utf-8")

    def strip_block(self, text: str, start: str, end: str) -> str:
        begin = text.find(start)
        if begin < 0:
            return text
        finish = text.find(end, begin)
        if finish < 0:
            return text[:begin]
        return text[:begin] + text[finish + len(end):]
