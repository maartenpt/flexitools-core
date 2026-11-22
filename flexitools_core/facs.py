"""Facsimile coordinates: the one notation for boxes on a page image, shared by every tool that writes or reads them.

    bbox="x1 y1 x2 y2"       absolute, pixels of the page image the boxes refer to
    bbox="pct:x,y,w,h"       relative, IIIF region syntax: percentages of the image's width and height
    bbox="pct:x,y,w,h,r"     the same rectangle turned r degrees clockwise about its centre (text lines on a slanted baseline)
    pb/@imgsize="W H"        the pixel size of the image the boxes refer to; pb/@bbox is NOT a size (it is the part of the image a
                             page covers), except that older files wrote "0 0 W H" there, which is still read as the size

Spec: ~/flexitools/dev/bbox-pct-rotation.md. Readers tell the forms apart by the `pct:` prefix only, and accept five values after it.
Only geometry on the page lives here (not where a box comes from): the tools' own shapes (a line's baseline, a word's rectangle) stay
theirs and use these functions to write and read.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

PCT = "pct:"


def num(v: float) -> str:
    """At most two decimals, no trailing zeros (12.50 -> 12.5, 3.00 -> 3, -0.001 -> 0)."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


@dataclass
class Box:
    """A box in pixels: the rectangle before rotation, and its rotation (degrees clockwise about the centre; 0 = upright)."""
    x1: float
    y1: float
    x2: float
    y2: float
    rot: float = 0.0

    @property
    def rect(self) -> list:
        return [self.x1, self.y1, self.x2, self.y2]

    def corners(self) -> list:
        cx, cy, w, h = (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2, self.x2 - self.x1, self.y2 - self.y1
        a = math.radians(self.rot)
        c, s = math.cos(a), math.sin(a)
        return [(cx + dx * c - dy * s, cy + dx * s + dy * c)
                for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]

    @property
    def envelope(self) -> list:
        """The axis-aligned box that holds it (for crops, hit images, search results)."""
        xs, ys = zip(*self.corners())
        return [min(xs), min(ys), max(xs), max(ys)]


def is_pct(value: Optional[str]) -> bool:
    return (value or "").strip().startswith(PCT)


def parse(value: Optional[str], width: Optional[float] = None, height: Optional[float] = None) -> Optional[Box]:
    """A bbox attribute as a Box in pixels. Relative values need the image size (width, height); None when the value is empty,
    malformed, or relative without a size."""
    v = (value or "").strip()
    if not v:
        return None
    try:
        if v.startswith(PCT):
            if not (width and height):
                return None
            t = [float(x) for x in v[len(PCT):].split(",")]
            if len(t) not in (4, 5):
                return None
            x, y, w, h = t[:4]
            return Box(x * width / 100, y * height / 100, (x + w) * width / 100, (y + h) * height / 100, t[4] if len(t) == 5 else 0.0)
        p = [float(t) for t in v.split()]
    except ValueError:
        return None
    return Box(*p) if len(p) == 4 else None


def format_abs(box) -> str:
    """"x1 y1 x2 y2" in whole pixels."""
    return " ".join(str(int(v)) for v in box[:4])


def format_pct(box, width: float, height: float, rot: float = 0.0) -> str:
    """box = x1, y1, x2, y2 in pixels (before rotation) -> "pct:x,y,w,h" (",r" when turned)."""
    x1, y1, x2, y2 = box[:4]
    vals = (100 * x1 / width, 100 * y1 / height, 100 * (x2 - x1) / width, 100 * (y2 - y1) / height)
    r = round(rot, 2)
    return PCT + ",".join(num(v) for v in vals) + ("," + num(r) if r else "")


def format_bbox(box, width: Optional[float] = None, height: Optional[float] = None, mode: str = "abs", rot: float = 0.0) -> str:
    """The value as written: relative when mode is "pct" and the image size is known, else absolute pixels (which never carry a rotation)."""
    if mode == "pct" and width and height:
        return format_pct(box, width, height, rot)
    return format_abs(box)


def imgsize_of(bbox: Optional[str]) -> str:
    """"W H" from a bbox that spans a whole page ("x1 y1 x2 y2", as hOCR and PDF give the page); "" when it is not one."""
    p = (bbox or "").split()
    if len(p) != 4:
        return ""
    try:
        w, h = float(p[2]) - float(p[0]), float(p[3]) - float(p[1])
    except ValueError:
        return ""
    return f"{w:g} {h:g}"


def pb_size(imgsize: Optional[str], bbox: Optional[str] = None) -> Optional[tuple]:
    """The size (W, H) of the image the boxes of a <pb> refer to: its imgsize="W H"; else (older files) a bbox that starts at the
    origin, "0 0 W H"; None when it has neither."""
    s = (imgsize or "").split()
    if len(s) == 2:
        try:
            return float(s[0]), float(s[1])
        except ValueError:
            pass
    p = (bbox or "").split()
    if len(p) == 4:
        try:
            x1, y1, x2, y2 = (float(v) for v in p)
        except ValueError:
            return None
        if x1 == 0 and y1 == 0:
            return x2, y2
    return None
