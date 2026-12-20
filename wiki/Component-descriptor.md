# `flexitools.json`: how a component describes itself

Every flexi* repo, and ttxmlcore, ships one file at its root, `flexitools.json`. It says what the component is, what it needs and how to see that it works.
Its installer copies it to `Resources/flexitools/NAME.json` of the layer it installs in (project, shared, modules). The admin page `flexitools-admin`
(`teitok_modules/flexitools-admin.php`, global administrators of the shared project only, read-only) reads the descriptors of all layers, runs their checks as the web server's user and shows
the result. `flexitools-checks.php` is the engine; it has no output of its own.

`install-flexitools.pl` also copies `flexitools_core/tools.json` (the directory of the family) to `Resources/flexitools/index.json`: that gives the list of tools
that have no descriptor in this TEITOK (not installed here).

## The file

    {
      "flexitools": 1,
      "name": "flexasr",                       # the component's name (what others "require")
      "title": "flexasr",
      "does": "one line for the page",
      "repo": "ufal/flexasr", "docs": "URL",
      "manifest": "flexasr-teitok",            # the installer's manifest (Resources/NAME.json), for the version shown
      "requires": [ {"component": "ttxmlcore", "why": "...", "optional": false, "fix": "..."} ],
      "install": { "text": "...", "commands": ["..."] },
      "checks": [ {"id": "...", "title": "...", "type": "...", ..., "level": "bad|warn", "after": "other check id", "fix": "what to do"} ]
    }

`level` is what a failing check counts as (default `bad`; `warn` for something that is fine for some uses). `after` skips the check unless that check passed
(a check that loads a file needs the files to be there). `scope: "project"` marks a check that depends on the project the page is opened in (the page runs in the shared project), so it is skipped there. `fix` is shown only when the check does not pass, in plain words: the admin page is for people who may have no command line, so it never shows commands. `cli` is a list of the commands (or notes) for someone with access to the server; the command-line check `flexitools-doctor.php` prints them under the failing check, and `install` (text and commands) when the component is not fine. A component with a `requires` entry whose component has no
descriptor here, or has problems of its own, is itself `bad` (`warn` when `optional`). A requirement can carry `present`, a check of the types below that says how to see that the component is there without a descriptor of its own (ttxmlcore ships with TEITOK: `{"type": "file_in_layer", "kind": "Sources", "file": "ttxmlcore.php"}`); when it passes, the requirement counts as met.

## Updating from the page

A catalog entry with `update: user` (and `installer`, the component's own installer relative to its checkout) can be brought up to date from the admin page, as the web server's user, without root:
`flexitools-update.php` fast-forwards the checkout (`git pull --ff-only` of the branch it is on; a checkout on a version, which is what the installer's stable channel leaves, moves forward along the
repository's release: `main` where it has the dev/main split, else its `stable` branch, else its default branch) and then runs the installer with fixed arguments (`--modules DIR` or `--shared DIR` for the layer the component is installed in, and `--keep-old`).
It does this only when the checkout's `origin` is the known repository, the checkout has no local changes and is not ahead of its branch, the web server can write to the checkout and to the layer, and the
component is already installed. The page first shows the commits and files that would change, and does nothing until a form carrying the session's token is posted.
A component with `install: user` (and an `installer`) that is not installed yet can be installed from the page too: it is cloned from its known repository into the git folder (when the web server can write there), and its installer is run with `--modules DIR` (when the modules layer is writable) or `--shared DIR`. Once its repository is public that will be parallel-worlds (its entry waits under `unpublished` in `tools.json` until then), and today the TEITOK pages of flexipipe and flexasr (the Python package of a tool is always installed from the command line). Everything else in the catalog (the search stack, TEITOK itself, and geomap and lexistore once they are public) is listed, with its status, and installed from the command line.
The output of each step goes to `log/flexitools-update-DATE.log` of the shared project, and the commit before the update is kept in `log/flexitools-previous-NAME.json`.

## What `flexitools install|update|check NAME` relies on (convention, 2026-12-12)

One command does the first installation, the update and the check of a component: clone the known repository into the git folder (kept pullable by its owner),
install the Python package into the environment, make the plain command, install the TEITOK pages, check. It can only do that the same way for every repository
when the repositories are the same in these respects, so this is the convention (the catalog entry in `tools.json` names what a repository has):

1. **Repository:** `repo` is `owner/name` on GitHub or GitLab, in the catalog. The address is built from that, never taken from the command line.
2. **A Python tool** installs with `pip install -e .` (editable: a `git pull` is an update), has a module that runs as `python -m COMMAND` and answers `--help` (its version is its distribution's: `pip install -e .` again refreshes it), and has
   flexitools-core as its one dependency that is not on PyPI (the command installs that first, from its checkout). `command` in the catalog is COMMAND.
3. **TEITOK pages** are in a flat `teitok_modules/`, installed by `teitok_modules/install-NAME.pl` (`installer` in the catalog) which takes `--shared DIR` or `--modules DIR`,
   `--user USER`, `--keep-old` and `--dry-run`, and writes the manifest `Resources/NAME-teitok.json` (`manifest` in the catalog); the descriptor `flexitools.json` says how to check it.
4. **Only what is built from source and needs root** (pando, fqs, flexencoder, xmlindexer, the stack around flexicorp) goes through `install-stack.pl` (`stack` in the catalog). A repository
   that needs no build does not get an entry there.

Where a repository differs today, the catalog carries the difference so that nothing breaks, and the repository is brought into line when it is next worked on:
installer names `install-teitok-modules.pl` (flexipipe), `install-teitok-ui.pl` (flexicorp) instead of `install-NAME.pl`; manifest names
`flexipipe-teitok-modules`, `flexalign-teitok-modules`, `xmlindexer-teitok-modules`, `parallel-worlds-modules`, `flexicorp-teitok-ui`, `geomap`, `lex-teitok` instead of `NAME-teitok`
(a renamed manifest is read under both names for one release). flexiconv and xmltokenizer have no TEITOK pages yet (flexiconv: see its `dev/REPO-TODO.md`).

`flexitools list` shows the whole catalog as one list and does not care what an entry is: the *kind* column says it (`python`, `executable`, `teitok`, or a mix such as `python + teitok`), derived from what the
catalog entry has (`command`, `probe`, `installer`/`manifest`). `flexitools info NAME` gives everything about one entry: what it is, whether and where it is here (environment, program path or
the layer of its TEITOK pages), its checkout (branch or release, origin, local changes), and the commands that install, update and check it. An entry that is only TEITOK pages (geomap, lexistore,
parallel-worlds, once their repositories are public) is installed, updated and checked by the same commands.

## The command: `flexitools install|update|check NAME`, `flexitools update`, `flexitools update all`

Clones the known repository into the git folder, installs the Python package (editable, into TEITOK's environment), makes the plain command, installs the TEITOK pages with the repository's own installer
and checks; the components built from source (`stack` in the catalog) are handed to `install-stack.pl`. Only what is named is touched: what a component `requires` (flexicorp: flexencoder, pando, fqs) is *said* when it is missing, and `--with-requires` installs it in the same run (only where missing or changed). The stack installer's own check covers the whole stack, so `install`/`update` skip it; `flexitools check` runs it.
`--dry-run` prints the steps and stops.

* **`flexitools update` and `flexitools update all` work like apt.** `sudo flexitools update` brings flexitools itself up to date and then lists the installed tools that have changed upstream (the new
  commits, as many as there are, and the last subjects); nothing else is touched. `sudo flexitools update all` (or `flexitools upgrade`) does the same and then updates every one of them, one after the other, and says which
  could not be (a checkout with local changes or commits of its own is left alone, and named). `flexitools update NAME` updates one, as before (`update flexitools` is just the first of these). With `--dry-run` only flexitools'
  own steps are printed: asking the repositories what has changed is left out. A tool counts as installed when its checkout is in the git folder and comes from the known repository.
* **It brings itself up to date first.** `install` and `update` pull the flexitools-core checkout (fast-forward, as its owner) and, when its code or catalog differs from what is running, reinstall it and run the
  same command again from the new copy (`FLEXITOOLS_NO_SELF_UPDATE=1` turns that off). A command installed before this existed has to be refreshed once by hand (`sh install.sh .` in the checkout).
* **A checkout whose origin is not a known repository is left alone** (the message names the origin it found). A server that is fed by hand (an origin that is a mirror or a local bare repository such as
  `/home/git/geomap.git`) says that it is meant: `git -C /home/git/geomap config flexitools.trust-origin true`. Only whoever can write the checkout's `.git` can set that; nothing comes from the command line.
* **`--dev` installs or updates from the development line:** `dev` where the repository has one, else `main`. For a stack component it is handed to `install-stack.pl --dev` (kept for later runs, for the entry's own
  parts only); for the others the checkout is put on that branch (a branch of its own stays). Nothing has to be moved to `stable` before a server can use it.
* **The release rule** (also the installer's stable channel and the admin page's): a detached checkout follows `main` where the repository has the dev/main split, else its `stable` branch, else its default branch.

## The page for the project's administrators: `action=flexitools`

One page with two functions, for the administrators of the project (an ordinary project administrator, who uses the tools for a corpus):

* **Without a file** (`index.php?action=flexitools`): the tools installed in this TEITOK as cards (what each does, its version) with the options that do not rely on a single XML file: set-up and models,
  transcription, OCR, alignment, search. The global administrators of the shared project also get the link to `flexitools-admin` (where things are installed, updated and checked) and the list of the rest of the family.
* **With a file** (`index.php?action=flexitools&cid=FILE`): what the installed tools can do with that file: annotate it, edit its transcript, correct its OCR ... each a link to the tool's page for that file.
  A file id with a folder trick, or a file that is not in the project, gives the page without a file.

What each tool offers comes from the `actions` of its catalog entry: `action` (the TEITOK page), `title`, `scope` (`corpus`, the default, or `file`: the page works on one XML file and gets `&cid=FILE`) and an optional `query` (`act=edit`).
A link is shown only where the page is installed. The page reads only files (manifests, the environment's package folders, the layers' `Sources/`): it starts no program and asks no repository.
`flexitools-tools.php` holds the data, so that a later page that chains the tools (convert, tokenize, tag, index) can use the same cards.

## The command-line check

    sudo -u www-data php teitok_modules/flexitools-doctor.php [--shared DIR] [--modules DIR] [--root DIR] [--no-network] [--refresh]

It runs the same checks and the same repository overview as the page, as the user you run it as (use the web server's user: that is who has to be able to run the tools and write the folders), finds the layers from the options, the
environment (`TT_SHARED`, `TT_MODULES`, `TT_GROUP`, `TT_ROOT`) or the TEITOK `.htaccess`, and exits with 0 (all fine), 1 (something to look at) or 2 (a problem). It changes nothing.

## Check types

| type | parameters | passes when |
|---|---|---|
| `file_in_layer` | `kind` (Sources, Scripts, Pages, Resources…), `file` | the file is in a layer (says which, and which copies it hides) |
| `files_present` | `kind`, `files` (list) or `glob` | all are there; `warn` when they come from different layers (may be different versions) |
| `manifest_current` | `component` (the installer manifest) | the manifest exists and every file it lists is there and unchanged (shows version, commit, date) |
| `command_runs` | `command` (or `setting` that names it), `args`, `timeout` | the command runs, as the web server's user |
| `env_or_setting` | `setting`, `env` (list), `is` (`file`, `executable`, `dir`) | it is set and points at what it should |
| `folder_exists` | `path` (or `setting`) | the folder exists in the project and can be read |
| `folder_writable` | `path` (or `setting`) | the web server can write in it |
| `php_call` | `kind`, `file`, `call` | the file loads and `call` (a function or `Class::method`) returns rows `[level, text]` |

Paths are relative to the project the page is opened in. Everything is read-only. A custom check is `php_call` into the component's own code, kept for what the
fixed types cannot say (ttxmlcore's `TTXMLCore::selfcheck()` says which indexer is used and what the fallback can read).

## The catalog and the overview

`flexitools_core/tools.json` is the catalog of known repositories (installed as `Resources/flexitools/index.json`): `tools` (the Python tools) and `components` (the rest). Each entry has
`repo` (`owner/name` on GitHub), `install` (`user`: the admin page may install it, `cli`: command line only; every entry is `cli` for now) and `manifest` (the installer's manifest, which
says what version is installed). The address is always built from `repo` as `https://github.com/OWNER/NAME.git`; the owners in `owners` (`ufal`, `maartenpt`) count as the same repository.

The admin page's "Known repositories" table reads the catalog and shows for each entry what this server has: the installed version, the branch the checkout in the stack's git folder follows
(the repository's default branch, or the branch the checkout was put on), and whether the repository has moved on. It asks the repositories with `git ls-remote` (all at once, answers kept for
a quarter of an hour in `tmp/flexitools-remote.json`), changes nothing, and does not look at a checkout whose `origin` is not the known repository. A private repository is reported as such.

## Adding a component

Write its `flexitools.json`, add `install_descriptor("$repo/flexitools.json", 'NAME')` to its installer (see flexasr's `install-flexasr.pl`; a repo without a
descriptor installs as before), and it appears on the page.

Descriptors exist for flexitools-core (this repository), flexasr and ttxmlcore; the other tools add theirs as they are moved over.
