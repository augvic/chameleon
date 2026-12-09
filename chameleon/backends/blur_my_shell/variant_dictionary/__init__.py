OPENING = "{[(<"
CLOSING = "}])>"


class VariantDictionary:
    """Reads and writes the top level of a GVariant dictionary in gsettings' text form, such as Blur my Shell's
    pipelines ({'name': {...}, ...}), keeping every value it does not touch exactly as it was written."""

    def entries(self, text: str) -> dict[str, str] | None:
        """Keys and their raw value text, or None when the text is not a dictionary."""
        body = text.strip()
        if body.startswith("@"):
            body = body.split(" ", 1)[1].strip() if " " in body else ""
        if not (body.startswith("{") and body.endswith("}")):
            return None
        entries: dict[str, str] = {}
        for part in self.split_top_level(body[1:-1]):
            key, separator, value = self.split_entry(part)
            if not separator:
                return None
            entries[key] = value
        return entries

    def render(self, entries: dict[str, str]) -> str:
        return "{" + ", ".join(f"{self.quote(key)}: {value}" for key, value in entries.items()) + "}"

    def quote(self, text: str) -> str:
        return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"

    def split_top_level(self, body: str) -> list[str]:
        parts: list[str] = []
        depth, quote, escaped, start = 0, "", False, 0
        for position, character in enumerate(body):
            if quote:
                if escaped:
                    escaped = False
                elif character == "\\":
                    escaped = True
                elif character == quote:
                    quote = ""
            elif character in "'\"":
                quote = character
            elif character in OPENING:
                depth += 1
            elif character in CLOSING:
                depth -= 1
            elif character == "," and depth == 0:
                parts.append(body[start:position])
                start = position + 1
        if body[start:].strip():
            parts.append(body[start:])
        return [part.strip() for part in parts if part.strip()]

    def split_entry(self, part: str) -> tuple[str, str, str]:
        if not part or part[0] not in "'\"":
            return "", "", ""
        quote, escaped = part[0], False
        for position in range(1, len(part)):
            character = part[position]
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                key = part[1:position].replace("\\'", "'").replace("\\\\", "\\")
                key_rest = part[position + 1 :].lstrip()
                if not key_rest.startswith(":"):
                    return "", "", ""
                return key, ":", key_rest[1:].strip()
        return "", "", ""
