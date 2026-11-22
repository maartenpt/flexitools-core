"""Which backend and model a task uses, apart from the router: the command line's routes and the user's own preferences.

Routes are flexipipe's spelling: ``--task-backend TASK=BACKEND[:MODEL]`` (repeatable), e.g. ``recognize=kraken:McCATMuS.mlmodel`` or ``layout=pero``.

Preferences live in the tool's config.json under ``prefer``, keyed ``TASK``, ``TASK:LANG`` or ``TASK:LANG:VARIANT`` (the variant is the tool's: flexocr's kind of source,
print or manuscript; ``*`` for any language), with the same ``BACKEND[:MODEL]`` value or a catalog id::

    {"prefer": {"recognize:lat:manuscript": "kraken:/models/McCATMuS.mlmodel", "layout": "kraken-layout"}}

The most specific key wins. The order of authority, as in flexipipe: the command line, then the user's preference, then the router; a preference that cannot be used
here is said and the router's choice is taken (a route given on the command line that cannot be used is an error).
"""

from __future__ import annotations

from typing import Iterable, Optional

from .home import Home


def parse_routes(values: Optional[Iterable[str]], option: str = "--task-backend") -> dict[str, tuple[str, Optional[str]]]:
    """``TASK=BACKEND[:MODEL]`` -> {task: (backend, model or None)}; ValueError for a malformed one."""
    out: dict[str, tuple[str, Optional[str]]] = {}
    for v in values or []:
        if "=" not in v:
            raise ValueError(f"{option} {v}: expected TASK=BACKEND[:MODEL], e.g. recognize=kraken:FILE")
        task, spec = v.split("=", 1)
        backend, _, model = spec.strip().partition(":")
        if not task.strip() or not backend:
            raise ValueError(f"{option} {v}: expected TASK=BACKEND[:MODEL]")
        out[task.strip().lower()] = (backend.strip(), model.strip() or None)
    return out


def key(task: str, lang: Optional[str] = None, variant: Optional[str] = None) -> str:
    parts = [task] + ([lang or "*"] if (lang or variant) else []) + ([variant] if variant else [])
    return ":".join(parts)


def check_key(k: str) -> str:
    parts = k.split(":")
    if not 1 <= len(parts) <= 3 or not all(parts):
        raise ValueError(f"preference key {k!r}: expected TASK, TASK:LANG or TASK:LANG:VARIANT (LANG may be *)")
    return k


def lookup(prefer: Optional[dict], task: str, lang: Optional[str] = None, variant: Optional[str] = None) -> Optional[tuple[str, str]]:
    """(key, value) of the most specific preference for the task, language and variant, or None."""
    if not prefer:
        return None
    tries = []
    if lang and variant:
        tries.append(f"{task}:{lang}:{variant}")
    if lang:
        tries.append(f"{task}:{lang}")
    if variant:
        tries.append(f"{task}:*:{variant}")
    tries.append(task)
    for k in tries:
        if prefer.get(k):
            return k, prefer[k]
    return None


def resolve(value: str, entries: dict) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """A route or preference value -> (backend, entry id, model value for the backend's model option).

    A catalog id (``kraken-layout``), or ``BACKEND:ID`` with ID a catalog id, names an entry; ``BACKEND:MODEL`` with MODEL not in the catalog is a model the backend
    takes as an option (a kraken file, a Tesseract language name); a bare ``BACKEND`` leaves the model to the router."""
    if value in entries:
        return None, value, None
    backend, _, model = value.partition(":")
    if model and model in entries:
        return backend or None, model, None
    return backend or None, None, model or None


def get_all(home: Home) -> dict:
    p = home.get("prefer", {})
    return p if isinstance(p, dict) else {}


def set_pref(home: Home, k: str, value: Optional[str]) -> None:
    """Set (or with value None, remove) one preference."""
    p = dict(get_all(home))
    if value:
        p[check_key(k)] = value
    else:
        p.pop(k, None)
    home.set("prefer", p)
