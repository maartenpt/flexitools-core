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

MIT; see LICENSE and CITATION.cff.
