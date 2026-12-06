from pathlib import Path

from ...environment import XcursorReader
from ...models import CursorImage, ThemeEntry
from ..icon_themes import IconThemes

PREVIEW_CURSORS: tuple[tuple[str, ...], ...] = (
    ("left_ptr", "default", "arrow"),
    ("hand2", "pointer", "pointing_hand"),
    ("xterm", "text", "ibeam"),
    ("watch", "wait"),
    ("crosshair", "cross"),
    ("fleur", "move", "size_all"),
)


class CursorThemes:
    def __init__(self, icon_themes: IconThemes, xcursor_reader: XcursorReader) -> None:
        self.icon_themes = icon_themes
        self.xcursor_reader = xcursor_reader

    def available(self) -> list[ThemeEntry]:
        return [entry for entry in self.icon_themes.all_entries() if entry.supports("cursors")]

    def cursor_file(self, theme: str, names: tuple[str, ...]) -> Path | None:
        for theme_name in self.icon_themes.inheritance_chain(theme):
            for location in self.icon_themes.locations(theme_name):
                for name in names:
                    candidate = location / "cursors" / name
                    if candidate.exists():
                        return candidate
        return None

    def sizes(self, theme: str) -> list[int]:
        path = self.cursor_file(theme, PREVIEW_CURSORS[0])
        sizes = self.xcursor_reader.nominal_sizes(path) if path else []
        return sizes or [24, 32, 48, 64]

    def preview_images(self, theme: str, size: int) -> list[CursorImage]:
        images: list[CursorImage] = []
        for names in PREVIEW_CURSORS:
            path = self.cursor_file(theme, names)
            image = self.xcursor_reader.best_image(path, size) if path else None
            if image is not None:
                images.append(image)
        return images
