"""Which tools of the family exist, and which are installed here.

The bundled ``tools.json`` lists the family. An installed tool registers itself in the entry point group ``flexitools.tools``: a function with no
arguments that returns a dict (``name``, ``version``, and optionally ``command``, ``home``, ``models_dir``, ``docs``). A tool that has not registered is
still found by its distribution (importlib.metadata) and its command on the PATH, so the directory is useful before every tool has moved.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from importlib import metadata, resources
from pathlib import Path
from typing import Optional

from . import environments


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


def venv_candidates() -> list[Path]:
    """The environments the tools may live in besides this one: the one FLEXITOOLS_VENV names, the ones recorded, TEITOK's own (the shared and the group project's
    Resources/venv, where the pages run `python -m TOOL`) and the usual /opt/NAME/.venv of a tool with its own."""
    from . import manage
    out: list[Path] = []
    cands = [os.environ.get("FLEXITOOLS_VENV", "")] + [(r or {}).get("venv", "") for r in environments.load().values()]
    for var in ("TT_SHARED", "TT_GROUP"):
        d = manage.teitok_var(var)
        cands.append(str(Path(d) / "Resources" / "venv") if d else "")
    cands += [str(p.parent.parent) for pat in ("/opt/*/.venv/bin/python", "/opt/*/venv/bin/python") for p in sorted(Path("/").glob(pat[1:]))]
    for c in cands:
        if c and (Path(c) / "bin" / "python").exists() and Path(c).resolve() not in {x.resolve() for x in out} and Path(c).resolve() != Path(sys.prefix).resolve():
            out.append(Path(c))
    return out


def _versions_in(venv: Path, names: list[str]) -> dict[str, str]:
    """Which of the tools are installed in the environment VENV, with their versions (one start of its Python)."""
    code = "import json,sys,importlib.metadata as m\nout={}\nfor n in sys.argv[1:]:\n    try: out[n]=m.version(n)\n    except Exception: pass\nprint(json.dumps(out))"
    try:
        r = subprocess.run([str(venv / "bin" / "python"), "-c", code, *names], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}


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
        rec = environments.load().get(t.name)
        if not t.installed and rec and rec.get("version") and (Path(rec["venv"]) / "bin" / "python").exists():      # it ran in another environment: it said where
            t.installed, t.version, t.info = True, rec.get("version"), {"elsewhere": True, "venv": rec["venv"]}
        if not t.installed and t.on_path:                          # the tools live in their own environments: its command on the PATH is found anyway
            t.installed, t.info = True, {"elsewhere": True}
            try:
                ver = subprocess.run([t.on_path, "--version"], capture_output=True, text=True, timeout=10).stdout.strip().split()
                t.version = ver[-1] if ver else None
            except Exception:
                pass
    missing = [t.name for t in out.values() if not t.installed]
    for v in venv_candidates() if missing else []:        # the tools live in the environments TEITOK runs them from, not in the one this command is in
        for name, ver in _versions_in(v, missing).items():
            t = out[name]
            if not t.installed:
                t.installed, t.version, t.info = True, ver, {"elsewhere": True, "venv": str(v)}
        missing = [n for n in missing if not out[n].installed]
    return sorted(out.values(), key=lambda t: (not t.installed, t.name))


def smoke(cmd: str, timeout: int = 60) -> Optional[str]:
    """Run ``cmd --help``: None when it works, else the last line of what it said (a missing module, a missing Python ...)."""
    try:
        r = subprocess.run([cmd, "--help"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return f"no answer within {timeout} s"
    except OSError as e:
        return f"cannot run: {e}"
    if r.returncode == 0:
        return None
    lines = [l.strip() for l in (r.stderr or r.stdout or "").splitlines() if l.strip()]
    return lines[-1] if lines else f"exit code {r.returncode}"


def doctor(run: bool = True) -> list[tuple[str, str, str]]:
    """Checks: (tool, status ok|warn|bad, what). A tool that is installed but whose command is not on the PATH is the usual trouble; with
    ``run`` each command is also started (``--help``), which finds a command that points at an environment that lacks the tool or one of its
    dependencies, and the Python a wrapper runs when that does not exist."""
    from concurrent.futures import ThreadPoolExecutor
    from . import settings
    ts = [t for t in tools() if t.installed]
    envs = {x.name: x for x in settings.collect()["tools"]}
    failures = {}
    if run:
        with ThreadPoolExecutor(max_workers=4) as ex:
            for t, res in zip(ts, ex.map(lambda t: smoke(t.on_path) if t.on_path else None, ts)):
                failures[t.name] = res
    rows = []
    for t in ts:
        e = envs.get(t.name)
        runs = f" (runs {e.effective})" if e and e.effective else ""
        if not t.on_path:
            rows.append((t.name, "bad", f"installed ({t.version}) but `{t.command}` is not on the PATH: flexitools install wrapper {t.name}"))
        elif e and e.ok is False:
            rows.append((t.name, "bad", f"{t.on_path} runs {e.effective}, which does not exist: flexitools install wrapper {t.name} --venv DIR --force"))
        elif failures.get(t.name):
            rows.append((t.name, "bad", f"{t.on_path}{runs} does not start: {failures[t.name]}"))
        elif t.info.get("venv"):
            rows.append((t.name, "ok", f"{t.version}, {t.on_path}, runs in {t.info['venv']}"))
        elif t.info.get("elsewhere"):
            rows.append((t.name, "warn", f"{t.version or '?'}, {t.on_path}: in another environment than this one; whether it registers itself cannot be seen from here"))
        elif not t.registered:
            rows.append((t.name, "warn", f"{t.version}, {t.on_path}; does not register itself with flexitools yet"))
        else:
            rows.append((t.name, "ok", f"{t.version}, {t.on_path}"))
    return rows
