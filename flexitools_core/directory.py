"""Which tools of the family exist, and which are installed here.

The bundled ``tools.json`` lists the family. An installed tool registers itself in the entry point group ``flexitools.tools``: a function with no
arguments that returns a dict (``name``, ``version``, and optionally ``command``, ``home``, ``models_dir``, ``docs``). A tool that has not registered is
still found by its distribution (importlib.metadata) and its command on the PATH, so the directory is useful before every tool has moved.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from importlib import metadata, resources
from typing import Optional


@dataclass
class Tool:
    name: str
    task: str = ""
    does: str = ""
    command: str = ""
    repo: str = ""
    installed: bool = False
    version: Optional[str] = None
    on_path: Optional[str] = None            # where its command is found
    registered: bool = False                 # it registers itself (entry point)
    info: dict = field(default_factory=dict)


def known() -> list[dict]:
    return json.loads(resources.files("flexitools_core").joinpath("tools.json").read_text(encoding="utf-8"))["tools"]


def _registered() -> dict[str, dict]:
    out = {}
    try:
        eps = metadata.entry_points(group="flexitools.tools")
    except Exception:
        return out
    for ep in eps:
        try:
            out[ep.name] = dict(ep.load()())
        except Exception as e:                                   # a tool that fails to describe itself is still listed
            out[ep.name] = {"error": f"{type(e).__name__}: {e}"}
    return out


def tools() -> list[Tool]:
    reg = _registered()
    out: dict[str, Tool] = {}
    for k in known():
        out[k["name"]] = Tool(k["name"], k.get("task", ""), k.get("does", ""), k.get("command", k["name"]), k.get("repo", ""))
    for name in reg:
        out.setdefault(name, Tool(name, command=name))
    for t in out.values():
        try:
            t.version, t.installed = metadata.version(t.name), True
        except metadata.PackageNotFoundError:
            pass
        if t.name in reg:
            t.registered, t.info = True, reg[t.name]
            t.installed = True
            t.version = t.info.get("version") or t.version
        t.on_path = shutil.which(t.command or t.name)
    return sorted(out.values(), key=lambda t: (not t.installed, t.name))


def doctor() -> list[tuple[str, str, str]]:
    """Checks: (tool, status ok|warn|bad, what). A tool that is installed but whose command is not on the PATH is the usual trouble."""
    rows = []
    for t in tools():
        if not t.installed:
            continue
        if not t.on_path:
            rows.append((t.name, "bad", f"installed ({t.version}) but `{t.command}` is not on the PATH: flexitools install wrapper {t.name}"))
        elif not t.registered:
            rows.append((t.name, "warn", f"{t.version}, {t.on_path}; does not register itself with flexitools yet"))
        else:
            rows.append((t.name, "ok", f"{t.version}, {t.on_path}"))
    return rows
