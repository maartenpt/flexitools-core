"""``flexitools settings``: where each tool's command is, which Python it runs, and which variables change that."""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import directory
from .home import Home
from .launcher import mark


@dataclass
class ToolSetting:
    name: str
    command: Optional[str]            # the command found on the PATH
    kind: str = ""                    # wrapper | link | script | -
    recorded: Optional[str] = None    # the Python/venv it was made for
    override: Optional[str] = None    # the variable that overrides it, if set
    effective: Optional[str] = None   # the Python that will run
    ok: Optional[bool] = None         # that Python exists
    home: Optional[str] = None
    home_exists: bool = False


def _python_of(venv: str) -> str:
    return str(Path(venv).expanduser() / "bin" / "python")


def _inspect(cmd: Optional[str], name: str) -> tuple[str, Optional[str]]:
    """(kind, recorded venv or python) of a command."""
    if not cmd:
        return "-", None
    p = Path(cmd)
    if p.is_symlink():
        return "link", str(p.resolve())
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")[:4000]
    except OSError:
        return "?", None
    if mark(name) in text:
        m = re.search(r"\$\{FLEXITOOLS_VENV:-([^}]+)\}", text)
        return "wrapper", m.group(1) if m else None
    m = re.search(r'(/[^\s"\']+/bin/python[\d.]*)', text)
    return "script", m.group(1) if m else None


def collect() -> dict:
    shared = os.environ.get("FLEXITOOLS_VENV")
    rows = []
    for t in directory.tools():
        if not t.installed:
            continue
        kind, rec = _inspect(t.on_path, t.name)
        s = ToolSetting(t.name, t.on_path, kind, rec)
        var = f"{t.name.upper()}_VENV"
        if os.environ.get(var):
            s.override, s.effective = var, _python_of(os.environ[var])
        elif kind == "wrapper" and shared:
            s.override, s.effective = "FLEXITOOLS_VENV", _python_of(shared)
        elif kind == "wrapper" and rec:
            s.effective = _python_of(rec)
        elif kind == "script" and rec:
            s.effective = rec
        elif kind == "link":
            s.effective = rec
        s.ok = Path(s.effective).exists() if s.effective else None
        h = Home(t.name).dir()
        s.home, s.home_exists = str(h), h.is_dir()
        rows.append(s)
    return {"python": sys.executable, "prefix": sys.prefix, "shared_venv": shared, "tools": rows,
            "path_dirs": [d for d in os.environ.get("PATH", "").split(os.pathsep) if d]}


def render(info: dict) -> str:
    out = [f"this Python        {info['python']}",
           f"FLEXITOOLS_VENV    {info['shared_venv'] or '(not set: each wrapper uses the environment it was made in)'}", ""]
    for s in info["tools"]:
        flag = {True: "", False: "  !! this Python does not exist", None: ""}[s.ok]
        out.append(f"{s.name}")
        out.append(f"  command   {s.command or '(not on the PATH)'}  [{s.kind}]")
        if s.recorded:
            out.append(f"  made for  {s.recorded}")
        if s.override:
            out.append(f"  override  ${s.override}")
        if s.effective:
            out.append(f"  runs      {s.effective}{flag}")
        out.append(f"  home      {s.home}{'' if s.home_exists else '  (does not exist yet)'}   (${s.name.upper()}_HOME)")
    out += ["", "Change the environment of one tool with $TOOL_VENV, of all wrappers with $FLEXITOOLS_VENV, or run `flexitools install wrapper TOOL --venv DIR --force`."]
    return "\n".join(out)
