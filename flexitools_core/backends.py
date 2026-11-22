"""Backends (engines, providers): what a tool's backend declares about itself, whether it can run here, and how a tool finds them.

A *backend* is a module or a package that does one task for a tool (flexocr: an OCR engine; flexipipe: a tagger; flexasr: a speech recogniser). It declares what it
needs in a :class:`ProviderSpec` (Python modules, programs on the PATH, an extra probe), so the router can tell which backends are usable here and say why not. A tool finds its
backends through a :class:`Registry`: the modules of its own ``PROVIDERS`` package (each with a ``PROVIDER`` attribute), the entry point group ``<tool>.providers`` (backends that
live in other packages and repositories: heavy ones, third-party ones), and classes registered at run time. A backend module must import without its heavy dependencies; those are
imported when it runs. How to write one: wiki/Writing-a-backend.md.
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import pkgutil
import shutil
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    tasks: tuple[str, ...]
    kind: str = "ocr"                          # the tool's own classification of the backend (flexocr: ocr (print) | htr (handwriting) | import)
    requires: tuple[str, ...] = ()             # importable Python modules
    programs: tuple[str, ...] = ()             # programs that must be on the PATH (tesseract, kraken, ...)
    needs_model: bool = True
    word_boxes: bool = True                    # tool-specific capability flags below: the tool's contracts say what they mean
    reads_layout: bool = False
    needs_layout: bool = False
    probe: Optional[Callable[[], str]] = None  # a further check: "" when usable, else why not (an engine in its own environment)
    description: str = ""
    url: Optional[str] = None                  # the backend's home page or project repository
    packages: tuple[str, ...] = ()             # pip requirements `<tool> install backend` puts into the running Python
    own_env: str = ""                          # or: a pip requirement installed into its own environment (<home>/envs/NAME), for engines whose dependencies clash
    install_instructions: str = ""             # what to do when it is not installed ("pip install flexocr-pero"); shown by `info backends`
    model_registry_url: Optional[str] = None   # a registry of its models, when it is not in the family's registry repository
    model_option: str = ""                     # the option that names its model (kraken: "model"), so `TASK=BACKEND:MODEL` can set it
    fetch_model: Optional[Callable[..., tuple]] = None   # fetch(model, dry_run=False) -> (ok, message): `<tool> install model BACKEND/MODEL`
    model_instructions: str = ""               # how its models are got when there is no fetch_model (shown by `install model`)


@dataclass
class Availability:
    usable: bool
    reason: str = ""


def installed(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def availability(spec: ProviderSpec) -> Availability:
    """Can this backend run here? Python modules, programs on the PATH, then its own probe."""
    missing = [m for m in spec.requires if not installed(m)]
    if missing:
        return Availability(False, "missing Python module(s): " + ", ".join(missing) + (f" ({spec.install_instructions})" if spec.install_instructions else ""))
    progs = [p for p in spec.programs if shutil.which(p) is None]
    if progs:
        return Availability(False, "program(s) not found on the PATH: " + ", ".join(progs) + (f" ({spec.install_instructions})" if spec.install_instructions else ""))
    why = spec.probe() if spec.probe else ""
    return Availability(not why, why)


@dataclass
class Context:
    """What a backend gets when it is made: its catalog entry, the options of the run, the language, a folder for its own files."""
    entry: Optional[Any] = None
    options: dict[str, Any] = field(default_factory=dict)
    language: Optional[str] = None
    workdir: Optional[str] = None


class Provider:
    """The base of a backend: a class with a ``spec`` and the methods of the task's contract (the tool defines the contracts: flexocr's Segmenter, Recognizer)."""
    spec: ProviderSpec

    def __init__(self, ctx: Context):
        self.ctx = ctx

    def version(self) -> Optional[str]:
        return None


@dataclass
class Registered:
    spec: ProviderSpec
    load: object                      # callable returning the Provider class (lazy import)
    origin: str                       # module or entry point
    error: Optional[str] = None       # why it could not be loaded (shown by `info backends`)


class Registry:
    """The backends of one tool: ``Registry("flexocr", "flexocr.providers")``."""

    def __init__(self, tool: str, package: str, skip: tuple[str, ...] = ("base",)):
        self.tool, self.package, self.skip = tool, package, skip
        self._extra: dict[str, Registered] = {}

    @property
    def group(self) -> str:
        return f"{self.tool}.providers"

    def register(self, cls: type, origin: str = "runtime") -> None:
        """Register a backend class at run time (tests, plugins loaded by hand)."""
        self._extra[cls.spec.name] = Registered(cls.spec, lambda c=cls: c, origin)

    def _builtin(self) -> dict[str, Registered]:
        out: dict[str, Registered] = {}
        pkg = importlib.import_module(self.package)
        for mod in pkgutil.iter_modules(pkg.__path__):
            if mod.name.startswith("_") or mod.name in self.skip:
                continue
            name = f"{pkg.__name__}.{mod.name}"
            try:
                m = importlib.import_module(name)
            except Exception as e:                   # a backend module must import without its heavy dependencies
                out[mod.name] = Registered(ProviderSpec(mod.name, ()), None, name, f"import failed: {e}")
                continue
            cls = getattr(m, "PROVIDER", None)
            if cls is not None:
                out[cls.spec.name] = Registered(cls.spec, lambda c=cls: c, name)
        return out

    def _plugins(self) -> dict[str, Registered]:
        out: dict[str, Registered] = {}
        for ep in entry_points(group=self.group):
            try:
                cls = ep.load()
                out[cls.spec.name] = Registered(cls.spec, lambda c=cls: c, f"entry point {ep.value}")
            except Exception as e:
                out[ep.name] = Registered(ProviderSpec(ep.name, ()), None, f"entry point {ep.value}", f"load failed: {e}")
        return out

    def all(self) -> dict[str, Registered]:
        reg = self._builtin()
        reg.update(self._plugins())
        reg.update(self._extra)
        return reg

    def status(self) -> list[tuple[Registered, Availability]]:
        """Every backend with whether it can run here (and why not)."""
        out = []
        for r in sorted(self.all().values(), key=lambda r: r.spec.name):
            out.append((r, Availability(False, r.error) if r.error else availability(r.spec)))
        return out

    def get(self, name: str) -> Registered:
        reg = self.all()
        if name not in reg:
            raise KeyError(f"unknown provider {name!r}; known: {', '.join(sorted(reg))}")
        r = reg[name]
        if r.error:
            raise RuntimeError(f"provider {name!r} is not usable: {r.error}")
        return r
