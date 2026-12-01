"""Where each tool last ran: ``~/.flexitools/environments.json`` (or ``$FLEXITOOLS_HOME``/environments.json).

A tool cannot announce its environment when pip installs it, but every time it starts and touches its folder (``Home``) it
records ``{tool: {"venv": sys.prefix, "version": ...}}`` here, only when that changed. ``flexitools install wrapper TOOL`` and
``flexitools list`` read it, so they find a tool in its own environment without being told. Only the tools of the family are recorded.
"""

from __future__ import annotations

import json
import os
import sys
from importlib import metadata
from pathlib import Path
from typing import Optional


def _file() -> Path:
    return Path(os.environ.get("FLEXITOOLS_HOME") or Path.home() / ".flexitools") / "environments.json"


def load() -> dict:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def venv_of(tool: str) -> Optional[Path]:
    v = (load().get(tool) or {}).get("venv")
    return Path(v) if v else None


def record(tool: str) -> None:
    """Remember the environment this tool runs in. Never raises: it must not get in a tool's way."""
    try:
        from . import directory
        if tool not in {k["name"] for k in directory.known()}:
            return
        try:
            version = metadata.version(tool)
        except metadata.PackageNotFoundError:
            return                                # not installed here (some other tool only looked at its folder): this is not its environment
        entry = {"venv": str(Path(sys.prefix)), "version": version}
        data = load()
        if data.get(tool) == entry:
            return
        data[tool] = entry
        f = _file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(f)
    except Exception:
        pass
