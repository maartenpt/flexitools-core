"""``flexitools``: list (which tools exist, which are installed), doctor (what is wrong), install wrapper TOOL (a plain command for a tool)."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, directory
from .util import human


def where(p) -> None:
    """Where things are, for install/update/check: the defaults come from the TEITOK installation and the stack's manifest."""
    p.add_argument("--git-folder", default="", help="where the checkouts are (default: the stack's git folder, /home/git)")
    p.add_argument("--venv", default="", help="the Python environment of the tool (default: the one recorded for it, FLEXITOOLS_VENV, else TEITOK's own)")
    p.add_argument("--shared", default="", help="TEITOK's shared project (default: TT_SHARED of the installation)")
    p.add_argument("--modules", default="", help="TEITOK's modules layer (default: TT_MODULES of the installation)")
    p.add_argument("--dev", action="store_true", help="install or update from the development line: `dev` where the repository has one, else `main` (for the stack, kept for later runs of install-stack.pl)")
    p.add_argument("--with-requires", dest="with_requires", action="store_true", help="also install, in the same run, what the component cannot work without (only where missing or changed)")
    p.add_argument("--dry-run", action="store_true", help="print the steps and do nothing")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="flexitools", description="The directory of the flexi* tools and what they share")
    ap.add_argument("--version", action="version", version=f"flexitools {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="the tools of the family, which are installed here, their versions")
    p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true", help="also the tools that are not installed")
    p = sub.add_parser("info", help="everything about one component: what it is, where it is, its checkout, its TEITOK pages, how to install and update it")
    p.add_argument("name")
    p.add_argument("--git-folder", default="", help="where the checkouts are (default: the stack's git folder, /home/git)")
    p = sub.add_parser("doctor", help="what is wrong: commands not on the PATH, commands that do not start (wrong environment, missing module), tools that do not register themselves")
    p.add_argument("--no-run", action="store_true", help="do not start the commands (--help), only look")
    p = sub.add_parser("settings", help="where each tool's command is, which Python it runs, and the variables that change that")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("install", help="install a component (clone, install, check), or `install wrapper TOOL`: a plain command for a tool")
    p.add_argument("what", help="a component of the family (flexitools list --all), or `wrapper`")
    p.add_argument("tool", nargs="?", help="with `wrapper`: the tool (its package must be installed in the venv)")
    p.add_argument("--path")
    p.add_argument("--force", action="store_true")
    p.add_argument("--add-to-path", dest="add_path", action="store_true", default=None, help="put the directory on the PATH in the shell's startup file when it is not there (asked when interactive)")
    q = sub.add_parser("update", help="`update`: bring flexitools itself up to date and list the installed tools that have changed; `update all`: and update them all; `update NAME`: one component (pull its checkout, reinstall, check)")
    q.add_argument("name", nargs="?", default=None, help="a component, or `all`; none: flexitools itself, and the list of what has changed")
    where(q)
    q = sub.add_parser("upgrade", help="the same as `update all`")
    where(q)
    q = sub.add_parser("check", help="check an installed component (the tool answers, TEITOK's checks as the web user)")
    q.add_argument("name", help="the component")
    where(q)
    where(p)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        ts = directory.entries()
        if a.json:
            print(json.dumps([t.__dict__ for t in ts], ensure_ascii=False, indent=1))
            return 0
        for t in ts:
            if not t.installed and not a.all:
                continue
            state = f"{t.version or '?'}" if t.installed else "not installed"
            print(f"{t.name:13} {' + '.join(t.kind):21} {state[:20]:20} {t.does if a.all or not t.installed else ''}")
        if not a.all:
            print("\n(--all: the tools that are not installed here too)")
        return 0
    if a.cmd == "info":
        from . import describe
        return describe.show(a.name, gitdir=a.git_folder)
    if a.cmd == "doctor":
        bad = 0
        for name, st, what in directory.doctor(run=not a.no_run):
            print(f"{'ok' if st == 'ok' else ('!!' if st == 'bad' else '..'):3}{name:12} {what}")
            bad += st == "bad"
        return 1 if bad else 0
    if a.cmd == "settings":
        from . import settings
        info = settings.collect()
        if a.json:
            info["tools"] = [s.__dict__ for s in info["tools"]]
            print(json.dumps(info, ensure_ascii=False, indent=1))
        else:
            print(settings.render(info))
        return 0
    if a.cmd == "install" and a.what == "wrapper":
        if not a.tool:
            ap.error("install wrapper needs the tool")
        from .launcher import install
        return install(a.tool, a.path, a.venv, a.force, add_path=a.add_path)
    if a.cmd in ("update", "upgrade") and (a.cmd == "upgrade" or a.name in (None, "all")):          # like apt: no name = itself and the news, all = everything that changed
        from . import manage
        return manage.update_all(a.name is None and a.cmd == "update", dry_run=a.dry_run, gitdir=a.git_folder, venv=a.venv, shared=a.shared, modules=a.modules, dev=a.dev, with_requires=a.with_requires)
    if a.cmd in ("install", "update", "check"):
        from . import manage
        name = a.what if a.cmd == "install" else a.name
        return manage.main(a.cmd, name, dry_run=a.dry_run, gitdir=a.git_folder, venv=a.venv, shared=a.shared, modules=a.modules, dev=a.dev if a.cmd != "check" else False, with_requires=a.with_requires)
    return 0


def run_cli():
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
