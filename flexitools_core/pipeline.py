"""The pipeline base: stages over a document, registered by name; one loop that never grows.

A stage is a function ``stage(doc, settings, run)`` that reads and writes the document only, so any stage can be re-run, resumed from a saved
document, or done outside the tool. The tool owns its stages (flexocr: layout, recognize ...; flexasr: diarize, transcribe ...), its document and its Settings
(subclass :class:`Settings`); the base owns what must be the same everywhere: the loop (:func:`run_stages`: unknown-stage check, ``doc.done``,
``doc.<stage>.json`` after each stage in ``keep_dir``), the provenance record of what produced what (:class:`Provenance`, :func:`provenance`),
the stage context (:class:`Run`), and quiet progress bars.

The document must have ``done`` (list of stage names) and ``to_json()``; it may have ``provenance`` (list) and ``run`` (dict).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

log = logging.getLogger("flexitools")


@dataclass
class Settings:
    """What every run asks for; a tool subclasses it with its own fields."""
    language: Optional[str] = None
    providers: dict[str, str] = field(default_factory=dict)   # stage -> backend (overrides the routing)
    models: dict[str, str] = field(default_factory=dict)      # stage -> catalog id (overrides the routing)
    options: dict[str, dict[str, Any]] = field(default_factory=dict)   # stage -> backend options
    keep_dir: Optional[Path] = None                           # save the document (and the backends' own files) here


@dataclass
class Provenance:
    """What did a stage: backend, model, where the model came from, its licence, the options it ran with."""
    stage: str
    provider: str
    model: Optional[str] = None
    source: Optional[str] = None
    revision: Optional[str] = None
    licence: Optional[str] = None
    restricted: list[str] = field(default_factory=list)
    settings: dict[str, Any] = field(default_factory=dict)
    version: Optional[str] = None


@dataclass
class Run:
    """What a stage gets besides the document and the settings: where to report, and how to get its backend. A tool adds its own fields in a subclass."""
    progress: Callable[[str], None] = lambda m: log.info(m)
    provider: Callable = lambda stage, settings, doc, engine=None: (_ for _ in ()).throw(NotImplementedError("no provider router given"))


def provenance(stage: str, backend, entry=None, options: Optional[dict] = None) -> Provenance:
    """The provenance record of a backend instance running a catalog entry (entry may be None: a backend that needs no model)."""
    e = entry
    rec = Provenance(stage=stage, provider=backend.spec.name, model=e.id if e else None, source=e.source if e else None,
                     revision=e.revision if e else None, licence=e.licence if e else None,
                     restricted=list(e.restricted) if e else [], settings={"options": options} if options else {})
    try:
        rec.version = backend.version()
    except Exception:
        pass
    return rec


def quiet(verbose: bool = False, tool: str = "") -> None:
    """The model libraries' own chatter stays out of the log (a task page shows it): progress bars, transformers' messages, repeated generation warnings.
    Call it before those libraries are imported. ``verbose`` (or ``$<TOOL>_LIBS_VERBOSE``) leaves them on, for debugging a model."""
    import warnings

    if verbose or (tool and os.environ.get(f"{tool.upper()}_LIBS_VERBOSE")) or (tool and logging.getLogger(tool).isEnabledFor(logging.DEBUG)):
        return
    os.environ.setdefault("TQDM_DISABLE", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    for pattern in (r".*torch_dtype.*", r".*torchcodec.*", r".*max_new_tokens.*", r".*generation flags.*"):
        warnings.filterwarnings("ignore", message=pattern)


def run_stages(doc, settings, stages: tuple, registry: dict, run, order: Optional[tuple] = None, keep_name: str = "doc") -> Any:
    """Run the named stages in the given order over doc; each is looked up in ``registry`` (name -> function). After each one its name goes on
    ``doc.done`` and, with ``settings.keep_dir``, the document is saved as ``<keep_name>.<stage>.json``."""
    unknown = [st for st in stages if st not in registry]
    if unknown:
        raise ValueError(f"unknown stage(s) {', '.join(unknown)} (stages: {', '.join(order or registry)})")
    keep = getattr(settings, "keep_dir", None)
    for st in stages:
        registry[st](doc, settings, run)
        doc.done.append(st)
        if keep:
            keep = Path(keep)
            keep.mkdir(parents=True, exist_ok=True)
            (keep / f"{keep_name}.{st}.json").write_text(doc.to_json(), encoding="utf-8")
    return doc
