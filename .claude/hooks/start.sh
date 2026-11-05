#!/bin/sh
# The start step. Claude Code runs it when a session opens in this folder (the SessionStart hook in
# .claude/settings.json, on startup), with sh on macOS and Linux and with Git Bash on Windows. What it prints
# reaches Claude as context, so the person can type any word and the session still starts right. It never runs
# python3 or git, since on a Mac without the developer tools each opens an install box, and it always exits 0,
# so a session never waits on it.

dir="${CLAUDE_PROJECT_DIR:-$PWD}"
# On Windows the folder comes as C:\..., which Git Bash reads best as /c/...
if command -v cygpath >/dev/null 2>&1; then
    dir="$(cygpath -u "$dir")"
fi

# Every command of the session sources scripts/kit_path.sh first, so python3 is the kit's Python 3.12 and
# lualatex the kit's TeX, from the moment setup installs them, with no change to any shell file.
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
    printf 'if [ -f "%s/scripts/kit_path.sh" ]; then . "%s/scripts/kit_path.sh"; fi\n' "$dir" "$dir" >> "$CLAUDE_ENV_FILE"
fi

if grep -q '^name = ""' "$dir/config/me.toml" 2>/dev/null; then
    echo "Setup has not run in this folder yet. If the first message is the instructions of a scheduled task, follow only those. Otherwise, whatever the first message says, start setup by .claude/commands/setup.md: greet the person in one plain line and begin with its Step 1."
elif grep -q '^url = "https' "$dir/config/me.toml" 2>/dev/null; then
    echo "If the first message is the instructions of a scheduled task, follow only those. Otherwise, whatever the first message says, run the session start steps of CLAUDE.md first, then answer it."
fi
exit 0
