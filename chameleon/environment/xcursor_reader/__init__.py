import struct
from pathlib import Path

from ...models import CursorImage

MAGIC = b"Xcur"
IMAGE_CHUNK_TYPE = 0xFFFD0002


class XcursorReader:
    def read(self, path: Path) -> list[CursorImage]:
        try:
            data = path.read_bytes()
        except OSError:
            return []
        if len(data) < 16 or data[:4] != MAGIC:
            return []
        header_size, _version, entry_count = struct.unpack_from("<III", data, 4)
        images: list[CursorImage] = []
        for index in range(entry_count):
            entry_offset = header_size + index * 12
            if entry_offset + 12 > len(data):
                break
            chunk_type, nominal_size, position = struct.unpack_from("<III", data, entry_offset)
            if chunk_type == IMAGE_CHUNK_TYPE:
                image = self.read_image(data, position, nominal_size)
                if image is not None:
                    images.append(image)
        return images

    def read_image(self, data: bytes, position: int, nominal_size: int) -> CursorImage | None:
        if position + 36 > len(data):
            return None
        _header, _type, _subtype, _version, width, height, hotspot_x, hotspot_y, _delay = struct.unpack_from(
            "<IIIIIIIII", data, position
        )
        pixel_start = position + 36
        pixel_end = pixel_start + width * height * 4
        if width > 1024 or height > 1024 or pixel_end > len(data):
            return None
        return CursorImage(nominal_size, width, height, hotspot_x, hotspot_y, data[pixel_start:pixel_end])

    def nominal_sizes(self, path: Path) -> list[int]:
        return sorted({image.nominal_size for image in self.read(path)})

    def best_image(self, path: Path, size: int) -> CursorImage | None:
        images = self.read(path)
        if not images:
            return None
        return min(images, key=lambda image: (abs(image.nominal_size - size), -image.nominal_size))
