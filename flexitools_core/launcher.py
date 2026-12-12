"""``TOOL install wrapper`` (or ``flexitools install wrapper TOOL``): a plain command that works whichever Python is active.

The launcher is a small shell script that runs ``python -m TOOL`` with the Python of a virtual environment: the one
this was made in, or another given with ``--venv``. The environment can be changed without writing the launcher again:
``$TOOL_VENV`` (this tool) or ``$FLEXITOOLS_VENV`` (all the tools of the ecosystem, which can share one environment)
take precedence over the one that was recorded. Same idea as ``flexipipe install wrapper`` (Unix only). One implementation for every tool.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

from . import environments

# commands whose Python package has another name
MODULES = {"flexitools": "flexitools_core"}


def mark(name: str) -> str:
    return f"# written by `{name} install wrapper`"


def script(name: str, venv: Path, module: Optional[str] = None) -> str:
    return f"""#!/bin/sh
{mark(name)}
# The Python it runs: ${name.upper()}_VENV, else $FLEXITOOLS_VENV (an environment shared by the ecosystem's tools), else the
# environment this was made in. Change it by setting a variable, or by running `{name} install wrapper --force` again.
VENV="${{{name.upper()}_VENV:-${{FLEXITOOLS_VENV:-{venv}}}}}"
exec "$VENV/bin/python" -m {module or name} "$@"
"""


def _on_path(d: Path) -> bool:
    return str(d) in os.environ.get("PATH", "").split(os.pathsep)


def default_dir() -> Path:
    """A directory that is already on the PATH, so the command works at once: /usr/local/bin when it can be written, else a
    writable ~/bin, ~/.local/bin or other directory under the home that is on the PATH (never a virtual environment's bin).
    Only when there is none: ~/.local/bin, which install() then offers to put on the PATH."""
    sysdir = Path("/usr/local/bin")
    if _on_path(sysdir) and sysdir.is_dir() and os.access(sysdir, os.W_OK):
        return sysdir
    home = Path.home()
    for d in [home / "bin", home / ".local" / "bin"] + [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]:
        try:
            under_home = home in d.resolve().parents
        except OSError:
            continue
        if under_home and _on_path(d) and d.is_dir() and os.access(d, os.W_OK) and not (d.parent / "pyvenv.cfg").exists() \
                and Path(sys.prefix) not in d.parents and ".git" not in d.parts:
            return d
    return home / ".local" / "bin"


def _rc_file() -> Optional[Path]:
    sh = Path(os.environ.get("SHELL", "")).name
    home = Path.home()
    if sh == "zsh":
        return home / ".zshrc"
    if sh == "bash":
        return home / (".bash_profile" if sys.platform == "darwin" else ".bashrc")
    return None


def add_to_path(d: Path, out: Callable[[str], None] = print) -> bool:
    """Append ``export PATH`` for d to the shell's startup file (once)."""
    rc = _rc_file()
    line = f'export PATH="{d}:$PATH"'
    if rc is None:
        out(f"unknown shell; add this to its startup file:  {line}")
        return False
    if rc.exists() and str(d) in rc.read_text(encoding="utf-8", errors="ignore"):
        out(f"{rc} already mentions {d}; open a new terminal (or: source {rc})")
        return True
    with rc.open("a", encoding="utf-8") as f:
        f.write(f"\n# added by flexitools\n{line}\n")
    out(f"added {d} to the PATH in {rc}; open a new terminal (or: source {rc})")
    return True


def _has(venv: Path, module: str) -> bool:
    py = venv / "bin" / "python"
    return py.is_file() and subprocess.run([str(py), "-B", "-c", f"import {module}"], capture_output=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}).returncode == 0      # -B: no .pyc (as root it would leave a root-owned __pycache__ in an editable tool's checkout)


def _venv_of_command(cmd: Path, name: str) -> Optional[Path]:
    """The environment an existing command of the tool runs in: a link into a venv's bin, a wrapper of ours, or a script that names a python."""
    if cmd.is_symlink():
        r = cmd.resolve()
        return r.parent.parent if r.parent.name == "bin" else None
    try:
        text = cmd.read_text(encoding="utf-8", errors="ignore")[:4000]
    except OSError:
        return None
    m = re.search(r"\$\{FLEXITOOLS_VENV:-([^}]+)\}", text) if mark(name) in text else None
    if m:
        return Path(m.group(1))
    m = re.search(r'(/[^\s"\']+)/bin/python[\d.]*', text)
    return Path(m.group(1)) if m else None


def discover(name: str, module: str) -> tuple[Optional[Path], str]:
    """Where the tool is installed, when it was not said: this environment, $TOOL_VENV, $FLEXITOOLS_VENV, then the environments of the
    commands of that name found on the PATH (a link into a venv, an earlier wrapper). Returns (venv, how it was found)."""
    cands: list[tuple[Path, str]] = [(Path(sys.prefix), "the environment this runs from")]
    for var in (f"{name.upper()}_VENV", "FLEXITOOLS_VENV"):
        if os.environ.get(var):
            cands.append((Path(os.environ[var]).expanduser(), f"${var}"))
    rec = environments.venv_of(name)
    if rec:
        cands.append((rec, "where it last ran, ~/.flexitools/environments.json"))
    for d in os.environ.get("PATH", "").split(os.pathsep):
        c = Path(d) / name
        if d and (c.is_file() or c.is_symlink()):
            v = _venv_of_command(c, name)
            if v:
                cands.append((v, f"the existing {c}"))
    seen = set()
    for v, how in cands:
        v = v.resolve() if v.exists() else v
        if v not in seen:
            seen.add(v)
            if _has(v, module):
                return v, how
    return None, ""


def install(name: str, path: Optional[str] = None, venv: Optional[str] = None, force: bool = False,
            out: Callable[[str], None] = print, *, add_path: Optional[bool] = None, module: Optional[str] = None) -> int:
    module = module or MODULES.get(name, name)
    if venv:
        v = Path(venv).expanduser().resolve()
    else:
        v, how = discover(name, module)
        if v is None:
            out(f"{name}: {module} is not installed in any environment I can find (this one, $FLEXITOOLS_VENV, where it last ran, the commands on the PATH); run the tool once from its environment, or; "
                f"give it:  --venv DIR")
            return 1
        if v != Path(sys.prefix).resolve():          # in this environment: nothing to say
            out(f"{name}: found {module} in {v} ({how})")
    py = v / "bin" / "python"
    if not py.is_file():
        out(f"{name}: no Python at {py} (give the virtual environment with --venv)")
        return 1
    if venv and not _has(v, module):
        out(f"{name}: {module} is not installed in {v}")
        return 1
    d = Path(path).expanduser() if path else default_dir()
    target = d / name
    if target.exists() or target.is_symlink():
        ours = target.is_file() and not target.is_symlink() and mark(name) in target.read_text(encoding="utf-8", errors="ignore")
        if not ours and not force:
            what = f"a link to {os.readlink(target)}" if target.is_symlink() else "a file that was not made by this command"
            out(f"{name}: {target} is {what}; use --force to replace it")
            return 1
    try:
        d.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            target.unlink()
        target.write_text(script(name, v, module), encoding="utf-8")
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError as e:
        out(f"{name}: cannot write {target}: {e}" + (" (try --path ~/.local/bin, or sudo)" if d == Path('/usr/local/bin') else ""))
        return 1
    out(f"{name}: installed {target} (runs {py})")
    if not _on_path(d):
        out(f"{d} is not on the PATH, so `{name}` is not found until it is.")
        if add_path is None and sys.stdin.isatty() and _rc_file() is not None:
            add_path = input(f"Add it to the PATH in {_rc_file()}? [Y/n] ").strip().lower() in ("", "y", "yes")
        if add_path:
            add_to_path(d, out)
        else:
            out(f"add it:  echo 'export PATH=\"{d}:$PATH\"' >> {_rc_file() or 'your shell startup file'}   (or run again with --add-to-path)")
    return 0
