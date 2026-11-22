"""Install a backend (the way flexipipe does: `flexipipe install spacy`; here `<tool> install backend NAME`).

A backend's spec says how it is installed:
  packages=("python-doctr[torch]",)   pip requirements put into the Python that runs the tool
  own_env="kraken"                    a pip requirement that gets its own virtual environment, <home>/envs/NAME (engines whose dependencies
                                      clash with the rest); the programs it brings are found again by extend_path()
  install_instructions                for what a program cannot do (tesseract is a system package): shown, nothing is run

    plan(spec, home)        the commands that would be run (a list of argument lists; [] when it is manual)
    install(spec, home)     run them; (ok, message)
    extend_path(home)       put <home>/envs/*/bin first on PATH, so a program of an own environment is found like any other
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

from .backends import ProviderSpec


def env_dir(home: Path, spec: ProviderSpec) -> Path:
    return Path(home) / "envs" / spec.name


def env_bins(home: Path) -> list[Path]:
    root = Path(home) / "envs"
    return sorted(p / "bin" for p in root.iterdir() if (p / "bin").is_dir()) if root.is_dir() else []


def extend_path(home: Path) -> None:
    add = [str(b) for b in env_bins(home)]
    if add:
        os.environ["PATH"] = os.pathsep.join(add + [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and p not in add])


def plan(spec: ProviderSpec, home: Path, python: str = sys.executable) -> list[list[str]]:
    if spec.own_env:
        env = env_dir(home, spec)
        py = str(env / "bin" / "python")
        cmds = [] if (env / "bin" / "python").exists() else [[python, "-m", "venv", str(env)]]
        return cmds + [[py, "-m", "pip", "install", spec.own_env]]
    if spec.packages:
        return [[python, "-m", "pip", "install", *spec.packages]]
    return []


def install(spec: ProviderSpec, home: Path, python: str = sys.executable, out: Callable[[str], None] = print,
            run: Optional[Callable[..., object]] = None, dry_run: bool = False) -> tuple[bool, str]:
    cmds = plan(spec, home, python)
    if not cmds:
        return False, f"{spec.name} is not installed by pip: " + (spec.install_instructions or "see its home page" + (f" ({spec.url})" if spec.url else ""))
    run = run or subprocess.run
    for c in cmds:
        out("$ " + " ".join(c))
        if dry_run:
            continue
        try:
            run(c, check=True)
        except (subprocess.CalledProcessError, OSError) as e:
            return False, f"{spec.name}: `{' '.join(c)}` failed ({e})"
    if not dry_run:
        extend_path(home)
    return True, f"{spec.name} installed" if not dry_run else f"{spec.name}: nothing run (dry run)"


def install_model(spec: ProviderSpec, model: str, dry_run: bool = False) -> tuple[bool, str]:
    """`<tool> install model BACKEND/MODEL`: the backend fetches it (spec.fetch_model), or what to do instead is said. Never run without being asked."""
    if spec.fetch_model:
        try:
            return spec.fetch_model(model, dry_run=dry_run)
        except (RuntimeError, OSError, ValueError) as e:
            return False, f"{spec.name}/{model}: {e}"
    return False, f"{spec.name} has no model download of its own: " + (spec.model_instructions or spec.install_instructions or "see its home page" + (f" ({spec.url})" if spec.url else ""))


def split_model_ref(ref: str) -> tuple[str, str]:
    """``BACKEND/MODEL`` or ``BACKEND:MODEL`` -> (backend, model); the model may contain further slashes (a Hub repository)."""
    cut = min((i for i in (ref.find("/"), ref.find(":")) if i > 0), default=-1)   # whichever comes first: a DOI or Hub id may hold the other
    if cut > 0 and ref[cut + 1:]:
        return ref[:cut], ref[cut + 1:]
    raise ValueError(f"{ref!r}: expected BACKEND/MODEL")
