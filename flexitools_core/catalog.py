"""The routing catalog: which backend and model does what, for which language: entries, layers, candidates with the reasons they cannot be used, the choice.

A tool hosts no models: an entry records only where a model comes from, its licence and restrictions, and what it covers. Entries come from the tool's bundled
``catalog/builtins.json``, then ``<home>/catalog/*.json`` (the user's own), then any extra folders (later ones override earlier ones by id). Routing picks the best entry
whose backend is usable here. What *best* means is partly the tool's: flexocr prefers the wanted kind of source (print / manuscript) and mode; flexasr will prefer something
else. So :func:`candidates` and :func:`choose` take ``rank`` and ``extra_why`` functions from the tool; the common rules (usable backend, language covered, needed options given,
restricted licences only when allowed, ``explicit`` entries only when asked for by name) are here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Callable, Optional, Type, TypeVar

from .backends import Registered, availability

E = TypeVar("E", bound="Entry")


@dataclass
class Entry:
    id: str
    task: str
    provider: str
    source: Optional[str] = None
    revision: Optional[str] = None
    licence: Optional[str] = None
    licence_verified: bool = False
    restricted: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=lambda: ["*"])
    scripts: list[str] = field(default_factory=lambda: ["*"])     # ISO 15924 (Latn, Latf, Cyrl, ...)
    priority: int = 0
    explicit: bool = False                    # only used when asked for by id or backend (never routed to)
    needs: list[str] = field(default_factory=list)   # options that must be set (e.g. a model file)
    options: dict[str, Any] = field(default_factory=dict)
    note: str = ""
    warning: str = ""
    preferred: list[str] = field(default_factory=list)   # the languages it is the recommended entry for ("*": any), as flexipipe's `preferred`
    speed: Optional[int] = None               # 1 (slow) .. 5 (fast), when measured; shown, not routed on
    accuracy: Optional[int] = None            # 1 .. 5, when measured (a `try` report); shown, not routed on

    def covers(self, lang: Optional[str]) -> bool:
        return "*" in self.languages or (lang is not None and lang in self.languages)

    def preferred_for(self, lang: Optional[str]) -> bool:
        return "*" in self.preferred or (lang is not None and lang in self.preferred)


def languages(entries: dict, task: Optional[str] = None) -> dict[str, list[str]]:
    """{language: [entry ids]} for the entries (of one task) that name languages; "*" holds the entries for any language."""
    out: dict[str, list[str]] = {}
    for e in entries.values():
        if task and e.task != task or getattr(e, "explicit", False):
            continue
        for lang in e.languages or []:
            out.setdefault(lang, []).append(e.id)
    return out


def read_layer(f: Path) -> list[dict]:
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("models", []) if isinstance(d, dict) else list(d)


def load(entry_cls: Type[E], bundled: Path, user_catalog: Optional[Path] = None, extra_dirs: Optional[list[Path]] = None, *,
         shared: Optional[list[list[dict]]] = None, prepare: Optional[Callable[[dict], dict]] = None) -> dict[str, E]:
    """The entries by id: the bundled file, then ``shared`` layers (the models repository, or its bundled snapshot), then the user's folder, then the extra folders;
    a later layer overrides an earlier one. ``prepare`` may rewrite each entry dict first (normalize its language codes)."""
    layers = [read_layer(bundled)] + list(shared or [])
    for d in ([user_catalog] if user_catalog else []) + list(extra_dirs or []):
        if d and d.is_dir():
            layers += [read_layer(f) for f in sorted(d.glob("*.json"))]
    known = {f.name for f in fields(entry_cls)}
    out = {}
    for layer in layers:
        for e in layer:
            e = prepare(dict(e)) if prepare else e
            out[e["id"]] = entry_cls(**{k: v for k, v in e.items() if k in known})
    return out


@dataclass
class Choice:
    provider: Registered
    entry: Optional[Entry]
    notes: list[str] = field(default_factory=list)
    options: dict[str, Any] = field(default_factory=dict)   # options the choice brings (a preference's model file), below the run's own


class NoChoice(RuntimeError):
    pass


def candidates(task: str, lang: Optional[str], allow_restricted: bool, entries: dict, providers: dict[str, Registered], given: Optional[dict] = None, *,
               rank: Optional[Callable[[Entry], tuple]] = None, extra_why: Optional[Callable[[Entry], list[str]]] = None):
    """Every entry for ``task``, best first, as (rank, entry, registered backend, reasons it cannot be used here: empty = usable).
    given: the options the run sets for this task, which count for an entry's needs too."""
    out = []
    for e in entries.values():
        if e.task != task:
            continue
        why = []
        reg = providers.get(e.provider)
        if reg is None:
            why.append(f"engine {e.provider!r} not installed")
        elif reg.error:
            why.append(reg.error)
        else:
            av = availability(reg.spec)
            if not av.usable:
                why.append(av.reason)
        if not e.covers(lang):
            why.append(f"does not cover language {lang}")
        missing = [o for o in e.needs if not (e.options.get(o) or (given or {}).get(o))]
        if missing:
            why.append("needs " + ", ".join(missing) + " (set it in a catalog entry of your own, in the tool's catalog folder, or on the command line)")
        if e.restricted and not allow_restricted:
            why.append("restricted licence (" + ", ".join(e.restricted) + "); allow with --allow-restricted")
        why += (extra_why(e) if extra_why else [])
        r = rank(e) if rank else (1 if e.preferred_for(lang) else 0, 1 if lang and lang in e.languages else 0, e.priority)
        out.append((r, e, reg, why))
    out.sort(key=lambda t: t[0], reverse=True)
    return out


def choose(task: str, lang: Optional[str], entries: dict, providers: dict[str, Registered], *, allow_restricted: bool = False, given: Optional[dict] = None,
           provider: Optional[str] = None, model: Optional[str] = None, rank: Optional[Callable[[Entry], tuple]] = None,
           extra_why: Optional[Callable[[Entry], list[str]]] = None, notes: Optional[Callable[[Entry], list[str]]] = None,
           prefer_model: Optional[str] = None, prefer_provider: Optional[str] = None, prefer_label: Optional[str] = None,
           late_check: Optional[Callable[[Entry], str]] = None, say_skipped: bool = False) -> Choice:
    """The best usable entry for the task, or one asked for by ``model`` (an id) or ``provider`` (a backend name). Raises NoChoice with every entry's reason.
    ``prefer_model`` / ``prefer_provider``: the user's preference (prefs.py); taken when usable, otherwise said in the notes and the router decides.
    ``late_check``: a check made only for the entry about to be chosen (it may be slow or go online: access to a gated model); "" = fine, else why not.
    ``say_skipped``: note the better-ranked entries that were passed over, and why."""
    cands = candidates(task, lang, allow_restricted, entries, providers, given, rank=rank, extra_why=extra_why)
    pnote = []
    if (prefer_model or prefer_provider) and not (model or provider):
        wanted = [c for c in cands if (c[1].id == prefer_model if prefer_model else c[1].provider == prefer_provider)]
        for _, e, reg, why in wanted:
            if not why and not (late_check and _late(late_check, e, why)):
                return Choice(reg, e, ["your preference: " + e.id] + (notes(e) if notes else []))
        what = prefer_label or prefer_model or prefer_provider
        pnote = [f"your preference {what} cannot be used here ({'; '.join(wanted[0][3]) if wanted else 'not in the catalog for ' + task}); the router chooses instead"]
    if model:
        cands = [c for c in cands if c[1].id == model] or _none(f"no catalog entry {model!r} for {task}")
    if provider:
        cands = [c for c in cands if c[1].provider == provider] or _none(f"no catalog entry for engine {provider!r}")
    for i, (_, e, reg, why) in enumerate(cands):
        if why or (e.explicit and not (model or provider)):
            continue
        if late_check and _late(late_check, e, why):
            continue
        skipped = [f"{x.id} ({'; '.join(w)})" for _, x, _, w in cands[:i] if w and x.priority > e.priority] if say_skipped else []
        return Choice(reg, e, pnote + (notes(e) if notes else []) + (["better entries skipped: " + ", ".join(skipped)] if skipped else []))
    lines = [f"  {e.id}: {'; '.join(why) or ('only when asked for' if e.explicit else '')}" for _, e, _, why in cands] or ["  (no entries)"]
    raise NoChoice(f"no usable {task} engine for language {lang}:\n" + "\n".join(lines))


def _late(check: Callable[[Entry], str], e: Entry, why: list[str]) -> bool:
    """Run the late check; a reason goes into the entry's reasons (so the error lists it). True when the entry cannot be used."""
    r = check(e)
    if r:
        why.append(r)
    return bool(r)


def _none(msg: str):
    raise NoChoice(msg)
