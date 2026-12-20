# flexitools-core

The distribution is `flexitools-core` (`pip install flexitools-core`; the name `flexitools` on PyPI belongs to another project), the Python package is `flexitools_core`, the command is `flexitools`.

The directory of the flexi* tools, and what they share. Pure Python, standard library only, so every tool can depend on it.

Install (a private environment, and a `flexitools` command on the PATH; asks before editing your shell startup file):

```
sh install.sh        # from a checkout; or: curl -fsSL <url>/install.sh | sh
```

```
flexitools list [--all]          # which tools exist, which are installed here, their versions
flexitools doctor                # installed tools whose command is not on the PATH, tools that do not register themselves
flexitools settings              # per tool: its command, the Python/venv it runs, the variables that change that, its home folder
flexitools install wrapper TOOL  # a plain `TOOL` command that works whichever Python is active
```

A tool registers itself in the entry point group `flexitools.tools` (`flexocr = "flexocr:tool_info"`, a function returning a dict with `name`, `version`, and
optionally `command`, `home`, `models_dir`, `docs`).

For tool authors, the shared base: `flexitools_core.home.Home(tool)` (the tool's folder and config), `flexitools_core.launcher.install(tool, ...)` (the plain command),
`flexitools_core.xmlpatch` (byte-preserving edits of start tags: the write-back every tool must agree on), `flexitools_core.util` (sizes), `flexitools_core.directory`.
More is planned in the order of dev/FLEXITOOLS-CORE.md (model and backend plumbing, the model report) as each tool is moved over.

## TEITOK

The shared PHP of the tools' TEITOK pages (`teitok_modules/`: the job runner, the guard, XML helpers) is installed by `teitok_modules/install-flexitools.pl`
into the TEITOK modules layer (`TT_MODULES`) or the shared project. Each component (this one, flexasr, ttxmlcore, ...) describes what it needs and how to check
it in a `flexitools.json` (format: [wiki/Component-descriptor.md](wiki/Component-descriptor.md)); its installer copies that to `Resources/flexitools/`, and the
page `index.php?action=flexitools-admin` (global administrators, from the shared project only) shows every component, its status and what to do about a problem, as the web server's user.

`install/` holds the scripts that install and check the whole TEITOK stack (TEITOK, flexicorp, pando, FQS, flexencoder, xmlindexer and the pages of the tools):
`install-teitok.pl` (a new machine, or an upgrade), `install-stack.pl` (the stack only, re-runnable; `--channel stable|edge`), `check-stack.pl`,
`create-project.pl`. See [install/README.md](install/README.md). The installer updates itself from this repository, so the `stable` channel follows `main`
(or a `stable` branch when there is one).

## The recommended workflow (and the one to test with)

1. **Start** with `install-teitok.pl` on a new machine, or with `install/install-stack.pl` on a machine where TEITOK is already installed (`--channel stable|edge`).
2. **From then on, everything goes through the `flexitools` command**: `flexitools install NAME`, `flexitools update` (itself, and the list of what has changed), `flexitools update all` (and all of that), `flexitools update NAME`, `flexitools check [NAME]`, `flexitools list`. It runs each tool's own installer
   (the pip install, the `teitok_modules/install-NAME.pl`, the manifest), checks the result, and keeps the record. Do not copy files into place, link them or run a tool's installer by hand on a machine you want to
   keep reproducible; if the command cannot do something a tool needs, that is a gap in the command or in the tool's descriptor (`flexitools.json`), to be fixed there.
3. **Test a change the same way**: publish it on the channel you test (`edge`, or the branch), then `flexitools update NAME` and `flexitools check NAME`; a change is not done until that works, because that is what users run.
   (A development setup with links into a checkout is fine for trying code, but it is not what proves that a repo installs: new files, a renamed installer or a missing requirement only show up with the real command.)

MIT; see LICENSE and CITATION.cff.
