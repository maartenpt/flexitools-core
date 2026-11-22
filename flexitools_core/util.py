"""Small helpers every tool needs."""

from __future__ import annotations

from pathlib import Path


def human(n: float) -> str:
    """A size in bytes as people read it: 15.4 MB, 285 MB, 1.3 GB."""
    n = float(n)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u in ("B", "KB") or n >= 100 else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} GB"


def dir_size(p) -> int:
    """The bytes of a file, or of everything under a folder."""
    p = Path(p)
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else 0
