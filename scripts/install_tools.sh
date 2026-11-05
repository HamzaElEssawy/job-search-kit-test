#!/bin/sh
# The tools this folder needs, installed without an admin password, with no change to PATH or to any shell file.
# Setup runs it, and running it again is safe: it skips whatever is there already.
#
#   sh scripts/install_tools.sh check     say what is there and what is missing, change nothing
#   sh scripts/install_tools.sh           install what is missing, then check
#
# This file has one job: get uv, the installer for Python, when it is missing, then hand over to
# scripts/install_tools.py, which does the rest with uv's own Python 3.12 and says where each tool goes.
# sh is there on macOS and Linux, and on Windows it comes with Git for Windows, as Git Bash.
# uv comes with curl or wget on macOS and Linux, and with PowerShell on Windows.
#
# It never runs python3, git or make. On a Mac without the developer tools each of those opens an install box,
# so only xcode-select -p, which prints a path and nothing else, looks for them.

here=$(cd "$(dirname "$0")/.." && pwd)
KIT_HOME="$HOME/.local/share/job-search-kit"

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) windows=1 ;;
    *) windows="" ;;
esac

say() { printf '%s\n' "$*"; }

# A path as a Windows program reads it. Git Bash has cygpath. Elsewhere the path stays as it is.
native() {
    if [ -n "$windows" ] && command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi
}

if [ -n "$windows" ]; then
    uv="$KIT_HOME/bin/uv.exe"
    py="$KIT_HOME/venv/Scripts/python.exe"
else
    uv="$KIT_HOME/bin/uv"
    py="$KIT_HOME/venv/bin/python3"
fi

if [ "${1:-}" = "check" ]; then
    # check changes nothing, so it never gets uv. The kit's own Python answers once it is there.
    if [ -x "$py" ]; then
        exec "$py" "$(native "$here/scripts/install_tools.py")" check
    fi
    missing=""
    if [ "$(uname -s)" = "Darwin" ]; then
        if xcode-select -p >/dev/null 2>&1; then say "developer tools: yes, so git works"
        else say "developer tools: missing. Git needs them. xcode-select --install opens the Mac's box"; missing="$missing developer-tools"; fi
    elif command -v git >/dev/null 2>&1; then say "git: yes"
    elif [ -n "$windows" ]; then say "git: missing. Git for Windows brings it, from https://git-scm.com/download/win"; missing="$missing git"
    else say "git: missing. It comes from the package manager, for example sudo apt install git, which asks for the password once"; missing="$missing git"; fi
    say "python: missing"
    say "tex: checked once Python is in"
    say "Missing:$missing python"
    exit 1
fi
if [ -n "${1:-}" ]; then
    say "Use: sh scripts/install_tools.sh [check]"
    exit 2
fi

mkdir -p "$KIT_HOME/bin"
if [ ! -x "$uv" ]; then
    say "Installing uv, the installer for Python (about 20 MB)."
    if [ -n "$windows" ]; then
        # UV_INSTALL_DIR keeps uv in the kit's folder, UV_NO_MODIFY_PATH leaves the user PATH alone.
        UV_INSTALL_DIR="$(native "$KIT_HOME/bin")" UV_NO_MODIFY_PATH=1 \
            powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex" >/dev/null 2>&1
    elif command -v curl >/dev/null 2>&1; then
        # UV_UNMANAGED_INSTALL keeps uv in the kit's folder and leaves the shell files and ~/.config alone.
        curl -LsSf https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$KIT_HOME/bin" sh >/dev/null 2>&1
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$KIT_HOME/bin" sh >/dev/null 2>&1
    else
        say "uv: missing. This computer has neither curl nor wget to download it."
        exit 1
    fi
fi
if [ ! -x "$uv" ]; then
    say "uv: missing. Its download did not finish. Run this again once the internet connection works."
    exit 1
fi

# Python 3.12 goes in the kit's folder too, with no copy in ~/.local/bin and no download cache.
# --managed-python: uv never runs a Python of the system's to look at it, such as the Mac's /usr/bin/python3.
UV_PYTHON_INSTALL_DIR="$(native "$KIT_HOME/python")"
UV_PYTHON_INSTALL_BIN=0
UV_NO_CACHE=1
export UV_PYTHON_INSTALL_DIR UV_PYTHON_INSTALL_BIN UV_NO_CACHE
exec "$uv" run --quiet --managed-python --no-project --python 3.12 "$(native "$here/scripts/install_tools.py")" "$@"
