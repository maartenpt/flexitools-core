"""What a catalog entry needs to run here, and how a tool lists its models: is its backend installed, is its model on the disk, how much room does it take (or would it take).

``flexipipe info models`` is the reference for the listing; this is the same for every tool. A tool says for each of its backends how to find that backend's weights (a *probe*:
docTR's cache, a Tesseract language file, a model file the user gives); the common questions (backend usable? what is on the disk? shared files counted once? what does the router
recommend?) and the table are here. Sizes of what is on the disk are measured; the sizes of what *would* be downloaded are estimates, marked ~, and left out where they are not known.
A comparison of models (try) uses only models that are ready: a model that is not on the disk is downloaded when first used, and on a server a trial of many costs gigabytes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from .backends import availability
from .util import dir_size, human  # noqa: F401


@dataclass
class Status:
    backend_ok: bool = True
    backend_why: str = ""
    downloaded: Optional[bool] = None        # None: no weights to fetch (bundled, or a file the user gives)
    files: list = field(default_factory=list)        # [(path, bytes)] of what is on the disk
    disk_bytes: int = 0
    download_mb: Optional[float] = None      # an estimate of what using it would download, when it is not downloaded
    where: str = ""

    @property
    def ready(self) -> bool:
        return self.backend_ok and self.downloaded is not False

    @property
    def state(self) -> str:
        if not self.backend_ok:
            return "backend missing"
        if self.downloaded is False:
            return "not downloaded"
        return "ready"


Probe = Callable[[Any, dict, Optional[str]], Status]          # (entry, the entry's options with the run's, language) -> the weights' state


def cache_home() -> Path:
    """The user's cache folder (XDG_CACHE_HOME, else ~/.cache): where Hugging Face, docTR and others keep what they download."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")


def hub_cache() -> Path:
    """Where the Hugging Face Hub keeps what it downloads: $HF_HUB_CACHE, else $HF_HOME/hub, else the user's cache folder."""
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    return Path(os.environ.get("HF_HOME") or cache_home() / "huggingface") / "hub"


def hf_probe(repo: str, download_mb: Optional[float] = None) -> Status:
    """A model on the Hugging Face Hub (``org/name``): whether it is in the cache and its size there. Uses huggingface_hub's own scan when it is installed, the folder otherwise."""
    st = Status()
    root = hub_cache()
    d = root / ("models--" + repo.replace("/", "--"))
    st.where = str(d)
    try:
        from huggingface_hub import scan_cache_dir
        info = scan_cache_dir(str(root))
        hit = next((r for r in info.repos if r.repo_id == repo and r.repo_type == "model"), None)
        present, size = hit is not None, (hit.size_on_disk if hit is not None else 0)
    except Exception:
        present, size = d.is_dir(), dir_size(d)
    if present:
        st.downloaded, st.disk_bytes = True, size
    else:
        st.downloaded, st.download_mb = False, download_mb
    return st


def status(entry, reg, lang: Optional[str] = None, given: Optional[dict] = None, probes: Optional[dict[str, Probe]] = None) -> Status:
    """The state of one catalog entry: its backend (installed and usable?), and the files of its model (the tool's probe for the backend)."""
    opts = {**(entry.options or {}), **(given or {})}
    av = availability(reg.spec) if reg is not None and not reg.error else None
    ok = bool(av and av.usable)
    why = av.reason if av and not av.usable else (reg.error if reg is not None and reg.error else "engine not installed")
    probe = (probes or {}).get(entry.provider)
    try:
        got = probe(entry, opts, lang) if probe else Status()
    except Exception:
        got = Status()
    got.backend_ok, got.backend_why = ok, why if not ok else ""
    return got


def info_rows(cands: Iterable[tuple], *, probes: Optional[dict[str, Probe]] = None, lang: Optional[str] = None, chosen: Optional[dict[str, str]] = None,
              user_choice: Optional[dict[str, str]] = None) -> list[dict]:
    """Rows for `info models`. cands: (entry, registered backend, reasons it cannot be used) for every entry of every task; chosen: the router's choice per task;
    user_choice: the entry the user's own preference (prefs.py) takes per task, when it can be used."""
    rows = []
    for e, reg, why in cands:
        st = status(e, reg, lang, None, probes)
        covers = e.covers(lang)
        rows.append({"id": e.id, "task": e.task, "backend": e.provider, "recommended": (chosen or {}).get(e.task) == e.id, "state": st.state, "backend_installed": st.backend_ok,
                     "downloaded": st.downloaded, "disk_bytes": st.disk_bytes, "download_mb": st.download_mb, "where": st.where, "files": [f for f, _ in st.files],
                     "licence": e.licence, "restricted": e.restricted, "kinds": getattr(e, "kinds", []), "languages": e.languages, "covers_language": covers, "needs": e.needs,
                     "preferred": getattr(e, "preferred_for", lambda _l: False)(lang), "user_preferred": (user_choice or {}).get(e.task) == e.id,
                     "speed": getattr(e, "speed", None), "accuracy": getattr(e, "accuracy", None),
                     "note": e.note, "usable_now": st.ready and not [w for w in why if not w.startswith("needs ")] and covers,
                     "why_not": ([] if st.backend_ok else [st.backend_why]) + [w for w in why if w != st.backend_why]})
    return rows


ORDER = {"ready": 0, "not downloaded": 1, "backend missing": 2}


def sort_rows(rows: list[dict], by: str = "state", main_task: str = "recognize") -> list[dict]:
    key = {"state": lambda r: (ORDER.get(r["state"], 3), r["task"] != main_task, r["id"]), "backend": lambda r: (r["backend"], r["task"] != main_task, r["id"]),
           "model": lambda r: r["id"], "task": lambda r: (r["task"] != main_task, r["id"])}[by]
    return sorted(rows, key=key)


def installed_only(rows: list[dict]) -> list[dict]:
    """`info models --installed`: what can run here now without a download (as flexipipe's `--installed`)."""
    return [r for r in rows if r["state"] == "ready"]


def total_disk(rows: list[dict]) -> int:
    """The bytes on the disk, files shared by several entries (docTR's detector) counted once; an entry known only by its folder and size (a Hub
    repository) counts once per folder."""
    seen, total = set(), 0
    for r in rows:
        if not r.get("files") and r.get("downloaded") and r.get("disk_bytes"):
            key = r.get("where") or r["id"]
            if key not in seen:
                seen.add(key)
                total += r["disk_bytes"]
            continue
        for f in r.get("files", []):
            if f not in seen:
                seen.add(f)
                try:
                    total += os.path.getsize(f)
                except OSError:
                    pass
    return total


def format_table(rows: list[dict], lang: Optional[str], kind: str = "") -> str:
    """The table `info models` prints."""
    rated = any(r.get("speed") or r.get("accuracy") for r in rows)
    bw = max([10] + [len(r["backend"]) for r in rows])
    tw = max([9] + [len(r["task"]) for r in rows])
    out = [f"{'model':26} {'task':{tw}} {'backend':{bw}} {'state':16} {'on disk / to download':22} {'languages':10} " + ("speed/acc  " if rated else "") + "licence"]
    for r in rows:
        size = human(r["disk_bytes"]) if r["downloaded"] and r["disk_bytes"] else (f"~{human(r['download_mb'] * 1048576)} to fetch" if r["download_mb"] else ("bundled / given" if r["downloaded"] is None else "?"))
        langs_ = "any" if r["languages"] == ["*"] else (",".join(r["languages"]) if len(r["languages"]) <= 2 else f"{len(r['languages'])} langs")
        mark = (" +" if r.get("user_preferred") else "") + (" *" if r["recommended"] else "")
        rate = (f"{r.get('speed') or '-'}/{r.get('accuracy') or '-'}".ljust(9) + "  ") if rated else ""
        out.append(f"{r['id'] + mark:26} {r['task']:{tw}} {r['backend']:{bw}} {r['state']:16} {size:22} {langs_:10} {rate}{r['licence'] or '?'}"
                   + ("" if r["covers_language"] or not lang else f"  (not {lang})"))
        if r["state"] == "backend missing" and r["why_not"]:
            out.append(f"{'':26} {r['why_not'][0][:100]}")
    if any(r.get("user_preferred") for r in rows):
        out.append("\n+ your own preference (config); it is used instead of the router's choice.")
    if rated:
        out.append("speed/acc: ratings 1 (low) to 5 (high), where measured.")
    out.append(f"\n* the router's choice for {lang or 'any language'}{', ' + kind if kind else ''}.   {human(total_disk(rows))} of models on the disk. A model that is not downloaded is fetched the first time it is used.")
    return "\n".join(out)
