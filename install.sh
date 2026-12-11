#!/bin/sh
# Bootstrap: one command that makes `flexitools` work in a new terminal, whatever Python is active.
#   curl -fsSL <url>/install.sh | sh        or, from a checkout:   sh install.sh [path-or-package]
# Makes a private environment (default ~/.flexitools/venv, or $FLEXITOOLS_VENV), installs flexitools-core into it,
# then writes the plain `flexitools` command to a directory on the PATH (offering to add one if there is none).
set -e
VENV="${FLEXITOOLS_VENV:-$HOME/.flexitools/venv}"
HERE="$(cd "$(dirname "$0")" && pwd)"
# From a checkout (pyproject.toml beside this script) install that checkout; the package name alone looks for it on PyPI.
if [ -n "$1" ]; then PKG="$1"; elif [ -f "$HERE/pyproject.toml" ] && grep -q 'name = "flexitools-core"' "$HERE/pyproject.toml"; then PKG="$HERE"; else PKG="flexitools-core"; fi
PY="${PYTHON:-python3}"
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --upgrade "$PKG"
exec "$VENV/bin/python" -m flexitools_core install wrapper flexitools --venv "$VENV" --force ${ADD_TO_PATH:+--add-to-path}
