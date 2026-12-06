from dataclasses import dataclass


@dataclass(frozen=True)
class CursorImage:
    nominal_size: int
    width: int
    height: int
    hotspot_x: int
    hotspot_y: int
    argb_pixels: bytes
