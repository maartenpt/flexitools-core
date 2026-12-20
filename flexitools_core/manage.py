"""``flexitools install|update|check NAME``: clone, install and check a component of the family.

What it does for a component of the catalog (``tools.json``):

* the stack components (``stack`` in the catalog: flexicorp, pando, fqs, flexencoder, xmlindexer, teitok) are handed to
  ``install/install-stack.pl --only NAME``, which already knows how to build them;
* every other one is done here: the checkout in the git folder (cloned from the known repository, kept pullable by its owner),
  the Python package in the environment (editable, so a pull is an update), the plain command, its TEITOK pages (the repository's own
  installer, with fixed arguments) and a check (the tool answers; the TEITOK checks of ``flexitools-doctor.php``, as the web user).

A plan is made first (``--dry-run`` prints it and stops); then the steps run in order and the first failing one stops the rest.
Nothing here takes a repository address from the command line: the address is built from the catalog.
"""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from . import environments

HOSTS = ("github.com", "gitlab.com")
HTACCESS = ("/var/www/html/teitok/.htaccess", "/srv/www/htdocs/teitok/.htaccess", "/Library/WebServer/Documents/teitok/.htaccess", "/var/www/localhost/htdocs/teitok/.htaccess")
NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


class ManageError(RuntimeError):
    pass


@dataclass
class Step:
    title: str
    argv: list = field(default_factory=list)      # the command, or
    call: Optional[Callable[[], None]] = None     # a function to call instead
    user: str = ""                                 # run as this user (only when we are root)
    cwd: Optional[Path] = None
    fatal: bool = True                             # a failing step stops the rest
    quiet: bool = False                            # show what it printed only when it fails


# ---------------------------------------------------------------- the catalog

def catalog() -> dict[str, dict]:
    from importlib import resources
    d = json.loads(resources.files("flexitools_core").joinpath("tools.json").read_text(encoding="utf-8"))
    out = {}
    for e in list(d.get("tools", [])) + list(d.get("components", [])):
        m = re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$", e.get("repo", ""))
        host = e.get("host", "github.com")
        if not e.get("name") or not m or host not in HOSTS:
            continue
        e = dict(e)
        e["url"] = f"https://{host}/{m.group(1)}/{m.group(2)}.git"
        e["checkout"] = m.group(2)
        e["remotes"] = [x.lower() for x in e.get("remotes", [])] or [f"{host}/{o}/{m.group(2)}".lower() for o in ("ufal", "maartenpt")]
        out[e["name"]] = e
    return out


def remote_key(url: str) -> str:
    m = re.match(r"^(?:https?://(?:[^@/]+@)?|git@|ssh://git@)(github\.com|gitlab\.com)[/:]([^/\s:]+)/([^/\s]+?)(?:\.git)?/?$", url.strip(), re.I)
    return f"{m.group(1)}/{m.group(2)}/{m.group(3)}".lower() if m else ""


# ---------------------------------------------------------------- where things are

def git_folder(given: str = "") -> Path:
    if given:
        return Path(given)
    mf = Path(os.environ.get("TEITOK_STACK_MANIFEST", "/usr/local/share/teitok-stack/manifest.json"))
    if mf.is_file():
        try:
            g = json.loads(mf.read_text()).get("git_folder")
            if g and Path(g).is_dir():
                return Path(g)
        except (OSError, ValueError):
            pass
    for d in ("/home/git", "/Users/Shared/git"):
        if Path(d).is_dir():
            return Path(d)
    raise ManageError("no git folder found: pass --git-folder")


def teitok_var(var: str) -> str:
    v = os.environ.get(var, "")
    if v:
        return v
    for ht in HTACCESS:
        try:
            for line in Path(ht).read_text().splitlines():
                m = re.match(rf"^\s*SetEnv\s+{var}\s+(\S+)", line)
                if m:
                    return m.group(1)
        except OSError:
            continue
    return ""


def layer(shared: str = "", modules: str = "") -> tuple[str, str]:
    """(flag, folder) where the TEITOK pages go: the modules layer when there is one, else the shared project."""
    modules = modules or teitok_var("TT_MODULES")
    shared = shared or teitok_var("TT_SHARED")
    if modules and Path(modules).is_dir():
        return "--modules", modules.rstrip("/")
    if shared and Path(shared).is_dir():
        return "--shared", shared.rstrip("/")
    raise ManageError("cannot tell where TEITOK's shared project is: pass --shared DIR (or --modules DIR)")


def owner_of(path: Path) -> str:
    return pwd.getpwuid(path.stat().st_uid).pw_name


def venv_for(name: str, given: str, shared: str) -> Path:
    """The environment a tool is installed in: the given one, the one recorded for it, FLEXITOOLS_VENV, the one it is already installed in, else TEITOK's own (Resources/venv of the shared project)."""
    for v in (given, environments.venv_of(name), os.environ.get("FLEXITOOLS_VENV", "")):
        if v and (Path(v) / "bin" / "python").exists():
            return Path(v)
    from . import directory
    for v in directory.venv_candidates():                     # the environment the tool is already in (the same places `flexitools list` looks), not a second copy elsewhere
        if name in directory._versions_in(v, [name]):
            return v
    s = shared or teitok_var("TT_SHARED")
    if s and (Path(s) / "Resources" / "venv" / "bin" / "python").exists():
        return Path(s) / "Resources" / "venv"
    raise ManageError(f"no Python environment for {name}: pass --venv DIR (the one TEITOK runs it from)")


# ---------------------------------------------------------------- git

def git_argv(args: list, cwd: Optional[Path] = None) -> tuple[list, Optional[str]]:
    """The command that runs git for a checkout, and the folder to run it from. Never write as the wrong user: as root, git in a checkout that belongs to the web user is run AS that user
    (a fetch or an index refresh by root leaves a root-owned .git/FETCH_HEAD or index that the owner's own pull then cannot open, and root is refused such a repository as `dubious
    ownership` anyway); and no optional locks, so that a read (status) never rewrites the index."""
    if cwd is not None and os.geteuid() == 0:
        try:
            owner = owner_of(Path(cwd))
        except (OSError, KeyError):
            owner = "root"
        if owner != "root":
            return ["sudo", "-n", "-u", owner, "git", "--no-optional-locks", "-C", str(cwd), *args], "/"
    return ["git", "--no-optional-locks", *args], (str(cwd) if cwd is not None else None)


def git(args: list, cwd: Optional[Path] = None) -> tuple[int, str]:
    argv, where = git_argv(args, cwd)
    p = subprocess.run(argv, cwd=where, capture_output=True, text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"})
    return p.returncode, (p.stdout or p.stderr).strip()


def checkout_state(d: Path, e: dict) -> dict:
    """The checkout of a component: {exists, branch ('' = detached), release (what a detached one follows), origin_ok, dirty}."""
    if not (d / ".git").exists():
        return {"exists": False}
    s = {"exists": True}
    s["branch"] = git(["symbolic-ref", "-q", "--short", "HEAD"], d)[1] if git(["symbolic-ref", "-q", "HEAD"], d)[0] == 0 else ""
    s["origin"] = git(["config", "--get", "remote.origin.url"], d)[1]
    # as written, not as rewritten by a url.insteadOf. A checkout whose origin is a mirror or a local bare repository (a server that is fed by hand) says so itself:
    # `git config flexitools.trust-origin true` in the checkout (only whoever can write its .git can set that; nothing comes from the command line)
    s["trusted"] = git(["config", "--type=bool", "--get", "flexitools.trust-origin"], d)[1] == "true"
    s["origin_ok"] = s["trusted"] or remote_key(s["origin"]) in e["remotes"]
    s["dirty"] = git(["status", "--porcelain", "--untracked-files=no"], d)[1] != ""
    return s


def follow_target(d: Path, state: dict) -> str:
    """What an update moves a checkout to: its own branch's remote, or (detached) the release: `main` where the repository has the dev/main split (main = released,
    dev = development), else its `stable` branch, else its default branch. The same rule as install-stack.pl's stable channel and the admin page."""
    if state["branch"]:
        return f"origin/{state['branch']}"
    has = lambda b: git(["rev-parse", "--verify", "-q", f"origin/{b}"], d)[0] == 0
    if has("dev") and has("main"):
        return "origin/main"
    if has("stable"):
        return "origin/stable"
    code, ref = git(["symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"], d)
    return ref if code == 0 and ref else "origin/main"


# ---------------------------------------------------------------- the plan

def stack_script(base: Path) -> Optional[Path]:
    for p in (Path(__file__).resolve().parent.parent / "install" / "install-stack.pl", base / "flexitools-core" / "install" / "install-stack.pl"):
        if p.is_file():
            return p
    return None


def plan(name: str, what: str, *, gitdir: str = "", venv: str = "", shared: str = "", modules: str = "", dev: bool = False, with_requires: bool = False) -> list[Step]:
    cat = catalog()
    if name not in cat:
        raise ManageError(f"unknown component {name!r} (known: {', '.join(sorted(cat))})")
    e = cat[name]
    base = git_folder(gitdir)
    if e.get("stack"):
        return plan_stack(e, what, base, cat, dev, with_requires)
    return plan_generic(e, what, base, venv, shared, modules, cat, dev)


def stack_parts(e: dict, cat: dict, with_requires: bool = False) -> tuple[list[str], list[str]]:
    """(all, own): the stack's parts to install for this entry: its own (an entry's `stack` may name several, comma separated), and with `with_requires` what it requires first.
    Nothing else is touched unless it is asked for."""
    own = [x for x in e["stack"].split(",") if x]
    allp: list[str] = []
    for r in (e.get("requires", []) if with_requires else []):
        if r in cat and cat[r].get("stack"):
            allp += [x for x in cat[r]["stack"].split(",") if x]
    allp += own
    return list(dict.fromkeys(allp)), own


def note_requirements(e: dict) -> None:
    """After an install or update of an entry that cannot work alone: which of the entries it requires are not here (said, not installed: only what was asked for is touched)."""
    from . import directory
    here = {t.name: t.installed for t in directory.entries()}
    missing = [r for r in e.get("requires", []) if not here.get(r)]
    if missing:
        print(f"      {e['name']} also needs {', '.join(missing)}, not installed here: " + "; ".join(f"sudo flexitools install {r}" for r in missing)
              + f" (or install {e['name']} again with --with-requires)")


def plan_stack(e: dict, what: str, base: Path, cat: Optional[dict] = None, dev: bool = False, with_requires: bool = False) -> list[Step]:
    script = stack_script(base)
    if not script:
        raise ManageError("install-stack.pl was not found (it is in the install/ folder of flexitools-core)")
    if what == "check":
        return [Step("check the stack", ["perl", str(script.with_name("check-stack.pl"))], fatal=False)]
    allp, own = stack_parts(e, cat or {e["name"]: e}, with_requires)
    extra = f" (with {', '.join(e.get('requires', []))}, where they are missing or changed)" if with_requires and e.get("requires") else ""
    # only the asked parts: the stack installer's own check is of the whole stack and would fail for the parts that were not asked for, so it is left to `flexitools check`
    steps = [Step(f"{what} {e['name']} with the stack installer{extra}", ["perl", str(script), "--only", ",".join(allp), "--no-check", *(["--force", ",".join(own)] if what == "install" else []), *(["--dev", ",".join(own)] if dev else [])])]
    if e.get("requires") and not with_requires:
        steps.append(Step("what it needs besides", call=lambda: note_requirements(e), fatal=False))
    return steps


def plan_generic(e: dict, what: str, base: Path, venv: str, shared: str, modules: str, cat: dict, dev: bool = False) -> list[Step]:
    name = e["name"]
    d = base / e["checkout"]
    st = checkout_state(d, e)
    steps: list[Step] = []
    root = os.geteuid() == 0
    if what != "check":
        steps += source_steps(e, what, d, st, base, root, dev)
        if e.get("command"):
            steps += python_steps(e, d, base, venv, shared, cat, root)
        if e.get("selfinstall"):
            steps += self_steps(d, root)
        if e.get("installer"):
            steps += pages_steps(e, d, shared, modules)
    steps += check_steps(e, venv, shared, modules)
    return steps


def remote_has_dev(url: str) -> bool:
    code, out = git(["ls-remote", "--heads", url, "dev"])
    return code == 0 and out != ""


def dev_branch(d: Path) -> str:
    """The development line of a checkout's repository: `dev` where it has one, else its default branch (main)."""
    if git(["rev-parse", "--verify", "-q", "origin/dev"], d)[0] == 0:
        return "dev"
    code, ref = git(["symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"], d)
    return ref.split("/", 1)[1] if code == 0 and "/" in ref else "main"


def source_steps(e: dict, what: str, d: Path, st: dict, base: Path, root: bool, dev: bool = False) -> list[Step]:
    if not st["exists"]:
        if what == "update":
            raise ManageError(f"{e['name']} is not installed here (no checkout at {d}): use install")
        steps = [Step(f"clone {e['url']}", ["git", "clone", "-q", e["url"], str(d)])]
        if dev and remote_has_dev(e["url"]):                  # the development line: the repository's own `dev` (a repository without one develops on main, which is what is cloned)
            steps.append(Step("check out dev", ["git", "-C", str(d), "checkout", "-q", "dev"]))
        if root and base.exists():
            owner = owner_of(base)
            if owner != "root":
                steps.append(Step(f"give the checkout to {owner} (so that it can be pulled by that user)", ["chown", "-R", owner, str(d)]))
        return steps
    if not st["origin_ok"]:
        raise ManageError(f"the checkout {d} does not come from a known repository: its origin is {st.get('origin') or '(none)'}, the known ones are {', '.join(e['remotes'])}: left alone (a mirror or a local repository that is meant: git -C {d} config flexitools.trust-origin true)")
    if dev and st["dirty"]:
        raise ManageError(f"the checkout {d} has local changes: left alone")
    who = owner_of(d) if root else ""
    if dev:                                                   # the development line, whatever the checkout was on: dev (else main); a branch of its own stays
        git(["fetch", "-q", "origin"], d)
        target = dev_branch(d)
        if st["branch"] and st["branch"] not in ("main", "master", "stable", target):       # main, master and stable are not "of its own": they move with the development line
            return [] if what == "install" else [Step(f"pull {st['branch']} (a branch of its own: fast-forward only)", ["git", "pull", "-q", "--ff-only", "origin", st["branch"]], user=who, cwd=d)]
        steps = [] if st["branch"] == target else [Step(f"check out {target} (the development line)", ["git", "checkout", "-q", target], user=who, cwd=d)]
        return steps + [Step(f"pull {target} (fast-forward only)", ["git", "pull", "-q", "--ff-only", "origin", target], user=who, cwd=d)]
    if what == "install" or not st["exists"]:
        return []
    if st["dirty"]:
        raise ManageError(f"the checkout {d} has local changes: left alone")
    target = follow_target(d, st)
    git(["fetch", "-q", "origin"], d)
    if git(["merge-base", "--is-ancestor", "HEAD", target], d)[0] != 0:
        raise ManageError(f"{target} is not a straight continuation of the checkout {d} (it has commits of its own): that needs a hand")
    if st["branch"]:
        return [Step(f"pull {st['branch']} (fast-forward only)", ["git", "pull", "-q", "--ff-only", "origin", st["branch"]], user=who, cwd=d)]
    return [Step(f"move the checkout to {target} (it follows the release)", ["git", "checkout", "-q", "--detach", target], user=who, cwd=d)]


def foreign_files(d: Path, uid: int, limit: int = 5) -> list[str]:
    """Files of the checkout that do not belong to UID (a build as root leaves `x.egg-info` and `build/` behind: the owner of the checkout can then no longer build it)."""
    out: list[str] = []
    for root_, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != ".git"]
        for n in dirs + files:
            try:
                if os.lstat(os.path.join(root_, n)).st_uid != uid:
                    out.append(os.path.join(root_, n))
            except OSError:
                continue
            if len(out) >= limit:
                return out
    return out


def ownership_steps(d: Path, who: str, root: bool) -> list[Step]:
    """When we are root: give a checkout back to WHO (the user that builds it) where files in it belong to someone else."""
    if not root or not who or who == "root" or not d.is_dir():
        return []
    try:
        uid = pwd.getpwnam(who).pw_uid
    except KeyError:
        return []
    bad = foreign_files(d, uid)
    return [Step(f"give {d} back to {who} (e.g. {Path(bad[0]).name}: left by a build as another user)", ["chown", "-R", who, str(d)])] if bad else []


def copy_source(d: Path, who: str = "") -> Path:
    """A clean copy of a checkout to build from (no .git, no build leftovers, no dev/ or tests/), owned by WHO: nothing is written into the checkout itself."""
    tmp = Path(tempfile.mkdtemp(prefix="flexitools-build-"))
    dst = tmp / d.name
    shutil.copytree(d, dst, ignore=shutil.ignore_patterns(".git", "*.egg-info", "build", "dist", "__pycache__", "tests", "dev", "tmp", "Old"))
    os.chmod(tmp, 0o755)
    if who and os.geteuid() == 0 and who != "root":
        for root_, dirs, files in os.walk(tmp):
            for n in [root_] + [os.path.join(root_, x) for x in dirs + files]:
                shutil.chown(n, who)
    return dst


def self_install(d: Path, who: str) -> None:
    """Install the command's own copy from a clean copy of its checkout (a build in the checkout as root would leave files there that its owner cannot update)."""
    src = copy_source(d, who)
    try:
        s = Step("pip", [sys.executable, "-m", "pip", "install", "-q", "--force-reinstall", "--no-deps", str(src)], user=who)
        r = subprocess.run(argv_of(s), capture_output=True, text=True, env=no_pyc())
        if r.returncode != 0:
            raise ManageError("pip failed: " + ((r.stderr or r.stdout).strip().splitlines() or ["no message"])[-1])
    finally:
        shutil.rmtree(src.parent, ignore_errors=True)


def python_steps(e: dict, d: Path, base: Path, venv: str, shared: str, cat: dict, root: bool) -> list[Step]:
    v = venv_for(e["name"], venv, shared)
    py = str(v / "bin" / "python")
    who = owner_of(v) if root else ""
    steps = ownership_steps(v, who, root)                      # an environment that was ever touched with sudo pip has root-owned files: its owner could not install into it
    has_base = subprocess.run([py, "-B", "-c", "import flexitools_core"], capture_output=True, env=no_pyc()).returncode == 0
    core = base / cat["flexitools"]["checkout"]
    if not has_base:
        if not (core / ".git").exists():
            raise ManageError(f"{e['name']} needs flexitools-core in {v}, and there is no checkout of it at {core}: run flexitools install flexitools first")
        steps += ownership_steps(core, who, root)
        steps.append(Step("flexitools-core into the environment (it is not on PyPI)", [py, "-m", "pip", "install", "-q", "-e", str(core)], user=who))
    steps += ownership_steps(d, who, root)
    steps.append(Step(f"{e['name']} into {v} (editable: a pull is an update)", [py, "-m", "pip", "install", "-q", "-e", str(d)], user=who))
    steps.append(Step(f"plain command {e['command']}", call=lambda: make_wrapper(e["command"], v), fatal=False))
    return steps


def self_steps(d: Path, root: bool) -> list[Step]:
    """The command is an installed copy of its checkout (install.sh pip-installs it): a pull alone would leave it as it was, so it is reinstalled into its own environment,
    from a clean copy of the checkout."""
    who = owner_of(Path(sys.prefix)) if root else ""
    who = who if who != "root" else ""
    return [Step("this command's own copy, from the checkout", call=lambda: self_install(d, who))]


def make_wrapper(tool: str, venv: Path) -> None:
    from .launcher import install
    install(tool, None, str(venv), False, add_path=False)


def pages_steps(e: dict, d: Path, shared: str, modules: str) -> list[Step]:
    flag, folder = layer(shared, modules)
    who = owner_of(Path(folder)) if os.geteuid() == 0 else ""
    argv = ["perl", e["installer"], flag, folder, "--keep-old"] + (["--user", who] if who and who != "root" else [])
    return [Step(f"TEITOK pages of {e['name']} into {folder}", argv, cwd=d)]


def check_steps(e: dict, venv: str, shared: str, modules: str) -> list[Step]:
    steps = []
    try:
        if e.get("command"):
            v = venv_for(e["name"], venv, shared)
            steps.append(Step(f"{e['command']} answers", [str(v / "bin" / "python"), "-m", e["command"], "--help"], fatal=False, quiet=True))
        flag, folder = layer(shared, modules)
        php = Path(folder) / "Sources" / "flexitools-doctor.php"
        if not php.is_file():
            php = Path(__file__).resolve().parent.parent / "teitok_modules" / "flexitools-doctor.php"
        who = owner_of(Path(folder)) if os.geteuid() == 0 else ""
        steps.append(Step("TEITOK's checks, as the web user", ["php", str(php), flag, folder, "--no-network", "--only", e["name"]], user=who if who != "root" else "", fatal=False))
    except ManageError as x:
        steps.append(Step(f"checks skipped: {x}", call=lambda: None, fatal=False))
    return steps


# ---------------------------------------------------------------- running it

def no_pyc() -> dict:
    """The environment of the programs we start: they must not write .pyc files. Run as root from an environment whose tool is installed editable, Python imports the tool from its
    checkout and would leave a root-owned __pycache__ in it (the checkout's owner, the web user, then cannot build it)."""
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def argv_of(s: Step) -> list:
    if s.user and os.geteuid() == 0 and s.user != "root":
        return ["sudo", "-n", "-u", s.user, *s.argv]
    return s.argv


def step_cwd(s: Step) -> Optional[Path]:
    """Where a step runs: its own folder, else `/` for a step run as another user (it keeps the folder the command was started in, and that may be one the other user cannot
    even look at: a home folder: then pip fails on the first relative entry of sys.path with `Permission denied: '__editable__…'`)."""
    return s.cwd or (Path("/") if s.user else None)


def run(steps: list[Step], dry: bool = False, out: Callable[[str], None] = print) -> int:
    for i, s in enumerate(steps, 1):
        shown = " ".join(argv_of(s)) if s.argv else "(in this process)"
        out(f"[{i}/{len(steps)}] {s.title}\n      $ {shown}")
        if dry:
            continue
        if s.call:
            try:
                s.call()
            except Exception as x:   # a wrapper that cannot be made is a warning, not the end of an installation
                out(f"      !! {x}")
                if s.fatal:
                    return 1
            continue
        r = subprocess.run(argv_of(s), cwd=step_cwd(s), capture_output=s.quiet, text=True, env=no_pyc())
        code = r.returncode
        if code != 0:
            if s.quiet:
                out("      " + "\n      ".join(((r.stderr or "") + (r.stdout or "")).strip().splitlines()[-4:]))
            out(f"      !! exit {code}" + ("" if s.fatal else " (continuing)"))
            if s.fatal:
                return code
    return 0


# ---------------------------------------------------------------- the command brings itself up to date first

def package_digest(pkg: Path) -> str:
    """A fingerprint of the command's code and catalog: its .py files and tools.json, by name and content."""
    h = hashlib.sha1()
    for f in sorted(list(pkg.glob("*.py")) + list(pkg.glob("tools.json"))):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def refresh_self(gitdir: str = "", out: Callable[[str], None] = print) -> None:
    """Before an install or an update: pull the checkout of flexitools-core (as its owner, fast-forward only) and, when its code differs from what is running, reinstall it
    and run the same command again from the new copy. An install or update then never works from an older catalog or older steps than the checkout has. A checkout that is not
    there, is not the known repository, has local changes or cannot be pulled is left alone (with a note); FLEXITOOLS_NO_SELF_UPDATE=1 turns this off."""
    if os.environ.get("FLEXITOOLS_NO_SELF_UPDATE") or os.environ.get("FLEXITOOLS_REFRESHED"):
        return
    try:
        e = catalog()["flexitools"]
        d = git_folder(gitdir) / e["checkout"]
        st = checkout_state(d, e)
        if not st["exists"]:
            return
        steps = source_steps(e, "update", d, st, d.parent, os.geteuid() == 0)
    except ManageError as x:
        out(f"flexitools: not bringing itself up to date first: {x}")
        return
    running = Path(__file__).resolve().parent
    before = package_digest(running)
    if steps and run(steps, out=out) != 0:
        out("flexitools: the checkout could not be pulled: going on with what is installed")
        return
    new = d / "flexitools_core"
    if not new.is_dir() or package_digest(new) == before:
        return
    if running != new.resolve():
        if run(self_steps(d, os.geteuid() == 0), out=out) != 0:
            out("flexitools: could not reinstall itself: going on with what is installed")
            return
    out("flexitools: newer code: running the command again from it")
    os.environ["FLEXITOOLS_REFRESHED"] = "1"
    os.execv(sys.executable, [sys.executable, "-I", "-m", "flexitools_core", *sys.argv[1:]])      # -I: not the current folder (inside the checkout it would import the checkout's package, and as root write __pycache__ there)


# ---------------------------------------------------------------- apt-like: `flexitools update` and `flexitools update all`

def outdated(gitdir: str = "", dev: bool = False, fetch: bool = True) -> list[dict]:
    """The installed components (those with a checkout in the git folder that comes from the known repository) and what an update would bring: {name, behind (commits),
    log (the last subjects), dirty, error}. `fetch` asks the repository (read-only for the working tree; as the checkout's owner)."""
    base = git_folder(gitdir)
    out, seen = [], set()
    for name, e in sorted(catalog().items()):
        d = base / e["checkout"]
        if d in seen:
            continue
        st = checkout_state(d, e)
        if not st["exists"] or not st["origin_ok"]:
            continue
        seen.add(d)
        rec = {"name": name, "behind": 0, "log": [], "dirty": st["dirty"], "error": ""}
        out.append(rec)
        if fetch and git(["fetch", "-q", "origin"], d)[0] != 0:
            rec["error"] = "the repository could not be reached"
            continue
        target = f"origin/{dev_branch(d)}" if dev else follow_target(d, st)
        code, n = git(["rev-list", "--count", f"HEAD..{target}"], d)
        if code != 0 or not n.isdigit():
            rec["error"] = f"cannot compare with {target}"
            continue
        rec["behind"] = int(n)
        if rec["behind"]:
            if git(["merge-base", "--is-ancestor", "HEAD", target], d)[0] != 0:
                rec["error"] = "has commits of its own: needs a hand"
            rec["log"] = [x for x in git(["log", "--format=%s", "-n", "3", f"HEAD..{target}"], d)[1].splitlines() if x]
    return out


def report(items: list[dict], out: Callable[[str], None] = print) -> list[str]:
    """Say which installed components have changed upstream (like `apt list --upgradable`); returns the names that `update all` would update."""
    todo = [x for x in items if x["behind"] and not x["error"] and not x["dirty"]]
    odd = [x for x in items if x["error"] or (x["dirty"] and x["behind"])]
    if todo:
        out(f"\n{len(todo)} installed {'tool has' if len(todo) == 1 else 'tools have'} changed:")
        for x in todo:
            out(f"  {x['name']:14} {x['behind']} new commit{'s' if x['behind'] != 1 else ''}" + (f"   ({'; '.join(x['log'])}{'; …' if x['behind'] > len(x['log']) else ''})" if x["log"] else ""))
    for x in odd:
        out(f"  {x['name']:14} left alone: " + (x["error"] or "it has local changes"))
    if todo:
        out("\nUpdate them all with `flexitools update all`, or one with `flexitools update NAME`.")
    elif not odd:
        out("\nEverything installed is up to date.")
    return [x["name"] for x in todo]


def update_all(names_only: bool, dry_run: bool = False, **where) -> int:
    """`flexitools update` (names_only: flexitools itself, then the list of what has changed) and `flexitools update all` (flexitools itself, then every installed tool that has)."""
    gitdir = where.get("gitdir", "")
    if not dry_run:
        refresh_self(gitdir)                                         # the newest catalog and steps first (runs the command again from them when its code changed)
    code = main("update", "flexitools", dry_run=dry_run, **where)    # flexitools itself
    if code:
        return code
    if dry_run:
        print("\n(dry run: what else has changed is not looked up)")
        return 0
    try:
        items = [x for x in outdated(gitdir, dev=where.get("dev", False)) if x["name"] != "flexitools"]
    except ManageError as x:
        print(f"flexitools update: {x}", file=sys.stderr)
        return 2
    if names_only:
        report(items)
        return 0
    names = report(items, out=lambda t: None)
    if not names:
        report(items)
        return 0
    failed = []
    for name in names:
        print(f"\n== {name}")
        if main("update", name, **where):
            failed.append(name)
    print(f"\nUpdated {len(names) - len(failed)} of {len(names)}." + (f" Not updated: {', '.join(failed)}." if failed else ""))
    report([x for x in items if x["name"] not in names])              # what was left alone, and why
    return 1 if failed else 0


def main(what: str, name: str, *, dry_run: bool = False, **where) -> int:
    if what in ("install", "update") and name != "flexitools" and not dry_run:
        refresh_self(where.get("gitdir", ""))
    try:
        steps = plan(name, what, **where)
    except ManageError as x:
        print(f"flexitools {what} {name}: {x}", file=sys.stderr)
        return 2
    return run(steps, dry_run)
