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
