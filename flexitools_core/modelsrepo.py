"""The family's models repository (ufal/flexipipe-models, to become flexitools-models): where the tools' model registries and shared resources live.

It hosts no models, only records of where they come from. A tool's registries are ``registries/<subdir>/<file>.json``, listed in ``registries/<subdir>/index.json``
(flexasr: ``registries/asr``), in flexipipe's registry structure (``version``, ``last_updated``, ``sources`` -> ``official`` / ``flexipipe`` / ``community`` lists of
models); language codes and names are ``resources/languages.json`` (the table :mod:`langs` can use). The base URL is ``models_repo`` in the tool's config.json or
``$<TOOL>_MODELS_REPO`` (an https URL, or ``file:///…`` for a local checkout).

    repo = ModelsRepo(Home("flexasr"), "asr")
    repo.entries()      # catalog entries (dicts) from every registry file, or None when it cannot be reached nor is cached
    repo.languages()    # rows of resources/languages.json, or None
"""

from __future__ import annotations

import os
from typing import Any, Optional

from .home import Home
from .remote import fetch_json

DEFAULT = "https://raw.githubusercontent.com/ufal/flexipipe-models/main"
SOURCES = ("official", "flexipipe", "community")
# Fields of the shared registry format a tool's catalog entry has its own equivalents for.
SHARED_ONLY = ("language_iso", "language_name", "preferred", "curated", "download_command")


def to_entry(m: dict[str, Any]) -> dict[str, Any]:
    """A shared-registry model record -> a catalog entry (as a dict): ``model`` is the id, ``description`` the note, ``language_iso`` the languages."""
    e = {k: v for k, v in m.items() if k not in SHARED_ONLY}
    e["id"] = e.pop("model")
    if "description" in e:
        e["note"] = e.pop("description")
    if "languages" not in e and m.get("language_iso"):
        e["languages"] = [x.strip() for x in str(m["language_iso"]).split(",") if x.strip()]
    return e


def from_entry(e: dict[str, Any]) -> dict[str, Any]:
    """A catalog entry -> a shared-registry model record (the inverse of :func:`to_entry`)."""
    m = {"model": e["id"], **{k: v for k, v in e.items() if k not in ("id", "note")}}
    if e.get("note"):
        m["description"] = e["note"]
    if m.get("languages", ["*"]) != ["*"]:
        m["language_iso"] = ",".join(m["languages"])
    return m


def registry_entries(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [to_entry(m) for src in SOURCES for m in (data.get("sources") or {}).get(src, [])]


class ModelsRepo:
    def __init__(self, home: Home, subdir: str, default: str = DEFAULT):
        self.home, self.subdir, self.default = home, subdir.strip("/"), default

    def base_url(self) -> str:
        url = os.environ.get(f"{self.home.tool.upper()}_MODELS_REPO") or self.home.get("models_repo") or self.default
        return url.rstrip("/")

    def entries(self, base: Optional[str] = None) -> Optional[list[dict[str, Any]]]:
        """Every entry of the tool's registries, or None when the repository cannot be reached (nor is cached)."""
        base = base or self.base_url()
        index = fetch_json(self.home, f"{base}/registries/{self.subdir}/index.json")
        if not index:
            return None
        out: list[dict[str, Any]] = []
        for name in index.get("files", []):
            data = fetch_json(self.home, f"{base}/registries/{self.subdir}/{name}")
            if data:
                out.extend(registry_entries(data))
        return out

    def languages(self, base: Optional[str] = None) -> Optional[list[dict[str, Any]]]:
        data = fetch_json(self.home, f"{base or self.base_url()}/resources/languages.json")
        return data.get("languages") if isinstance(data, dict) else None
