"""A JSON file from an http(s) or file URL, with a local cache in the tool's folder (``<home>/cache``).

Used for the family's models repository (registries, languages.json): a fresh cached copy is used as is; otherwise the URL is fetched and cached, and when that
fails (offline, not published yet) a stale cached copy is used. Returns None when there is nothing at all, so callers fall back to bundled data. Cached copies are
kept for a day; ``<tool> --refresh-cache`` (:func:`refresh`) or ``$<TOOL>_REFRESH_CACHE`` ignores them.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import unquote, urlparse

from .home import Home

log = logging.getLogger(__name__)
MAX_AGE = 24 * 3600
_refresh: set[str] = set()


def refresh(tool: str) -> None:
    """Ignore the cached copies for this run (``--refresh-cache``)."""
    _refresh.add(tool)


def _read_url(url: str, timeout: float, agent: str) -> Any:
    u = urlparse(url)
    if u.scheme in ("", "file"):
        return json.loads(Path(unquote(u.path)).read_text(encoding="utf-8"))
    from urllib.request import Request, urlopen

    with urlopen(Request(url, headers={"User-Agent": agent}), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def cache_path(home: Home, url: str) -> Path:
    name = Path(urlparse(url).path).name or "index"
    return home.dir() / "cache" / f"{hashlib.sha1(url.encode()).hexdigest()[:12]}-{name}"


def fetch_json(home: Home, url: str, max_age: float = MAX_AGE, timeout: float = 10.0, refresh_now: bool = False) -> Optional[Any]:
    """The JSON at ``url`` (cached for ``max_age`` seconds in the tool's folder; local files are always read directly). ``refresh_now``: ignore the cache."""
    if urlparse(url).scheme in ("", "file"):
        try:
            return _read_url(url, timeout, home.tool)
        except Exception as e:
            log.debug("cannot read %s: %s", url, e)
            return None
    p = cache_path(home, url)
    if refresh_now or home.tool in _refresh or os.environ.get(f"{home.tool.upper()}_REFRESH_CACHE"):
        max_age = 0
    if p.is_file() and time.time() - p.stat().st_mtime < max_age:
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    try:
        data = _read_url(url, timeout, home.tool)
    except Exception as e:
        log.debug("cannot fetch %s: %s", url, e)
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
        except Exception:
            return None
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data
