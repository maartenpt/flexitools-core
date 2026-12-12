"""``flexitools info NAME``: what one component of the family is, whether and where it is here, and how to install, update and check it."""

from __future__ import annotations

import sys
from pathlib import Path

from . import directory, manage


def facts(name: str) -> list[tuple[str, str]]:
    cat = manage.catalog()
    if name not in cat:
        raise manage.ManageError(f"unknown component {name!r} (flexitools list --all)")
    e = cat[name]
    t = next((x for x in directory.entries() if x.name == name), None)
    rows = [("name", name), ("what it does", e.get("does", "")), ("kind", " + ".join(directory.kind_of(e))), ("task", e.get("task", "")), ("repository", e["url"])]
    if t is not None and t.installed:
        rows.append(("installed", f"{t.version or '?'}" + (f", {t.on_path}" if t.on_path else "") + (f", in {t.info['venv']}" if t.info.get("venv") else "")))
    else:
        rows.append(("installed", "no"))
    pages = (t.info.get("pages") if t else None) or directory.pages_manifest(e["manifest"]) if e.get("manifest") else None
    if pages:
        rows.append(("TEITOK pages", f"{pages['version'] or pages['commit']} in the {pages['layer']} layer ({pages['folder']})"))
    elif e.get("installer") or e.get("manifest"):
        rows.append(("TEITOK pages", "not installed" + (f" (installer: {e['installer']})" if e.get("installer") else "")))
    try:
        d = manage.git_folder() / e["checkout"]
        st = manage.checkout_state(d, e)
        if st["exists"]:
            desc = manage.git(["describe", "--tags", "--always"], d)[1]
            rows.append(("checkout", f"{d}, " + (f"on branch {st['branch']}" if st["branch"] else "detached (follows the release)") + f", at {desc}"
                         + ("" if st["origin_ok"] else ", ORIGIN IS NOT THE KNOWN REPOSITORY") + (", local changes" if st["dirty"] else "")))
        else:
            rows.append(("checkout", f"none ({d} would be it)"))
    except manage.ManageError as x:
        rows.append(("checkout", str(x)))
    how = "install-stack.pl (it needs root and builds it)" if e.get("stack") else "flexitools itself (clone, install, check)"
    rows.append(("installed by", how))
    rows.append(("commands", f"sudo flexitools install {name} | update {name} | check {name}"))
    page = [x for x in ("install", "update") if e.get(x) == "user"]
    rows.append(("admin page", ("can " + " and ".join(page) + " it") if page else "lists it; install and update are from the command line"))
    if e.get("note"):
        rows.append(("note", e["note"]))
    return rows


def show(name: str, out=print) -> int:
    try:
        rows = facts(name)
    except manage.ManageError as x:
        print(f"flexitools info: {x}", file=sys.stderr)
        return 2
    for k, v in rows:
        out(f"{k + ':':15} {v}")
    return 0
