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
# A checkout is built from a clean copy: a build in place (as root, often) leaves flexitools_core.egg-info and build/ in it, which then stops whoever owns the checkout from building it.
if [ -d "$PKG" ]; then
	TMP="$(mktemp -d)"
	( cd "$PKG" && tar --exclude=.git --exclude='*.egg-info' --exclude=build --exclude=dist --exclude=__pycache__ --exclude=dev --exclude=tests --exclude=tmp -cf - . ) | ( mkdir "$TMP/src" && cd "$TMP/src" && tar -xf - )
	"$VENV/bin/python" -m pip install --quiet --upgrade --force-reinstall --no-deps "$TMP/src"
	rm -rf "$TMP" "$PKG/flexitools_core.egg-info"                # the copy, and an egg-info an earlier run left in the checkout
else
	"$VENV/bin/python" -m pip install --quiet --upgrade "$PKG"
fi
exec "$VENV/bin/python" -m flexitools_core install wrapper flexitools --venv "$VENV" --force ${ADD_TO_PATH:+--add-to-path}
