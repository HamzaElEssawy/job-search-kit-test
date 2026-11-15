#!/bin/sh
# The start step. Claude Code runs it when a session opens in this folder (the SessionStart hook in
# .claude/settings.json, on a new chat, an old chat opened again and a clear), with sh on macOS and Linux and with Git Bash on Windows. What it prints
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

# Setup's draft (its part The draft: where setup stopped). Only a step line of digits and dots is read, so no other
# word of the draft reaches the chat from here. Setup's close empties the draft, which then reads as none.
step=""
if [ -f "$dir/config/setup_draft.toml" ]; then
    step="$(sed -n 's/^step = "\([0-9][0-9.]*\)"[[:space:]]*$/\1/p' "$dir/config/setup_draft.toml" 2>/dev/null | head -n 1)"
fi

# A press timer they said yes to in a chat with no tool for scheduled tasks: setup's Step 8 keeps that yes in the
# press timer's own switch, so the switch is on while config/timers.toml holds no day for it. Only the lines of its own
# section are read, so another job's switch counts for nothing, and a Windows line end changes nothing.
timer=""
if sed -n '/^\[schedule\.pickup\]/,/^\[/p' "$dir/config/controls.toml" 2>/dev/null | grep -q '^enabled = true' \
    && ! sed -n '/^\[made\]/,/^\[/p' "$dir/config/timers.toml" 2>/dev/null | grep -q '^pickup = "'; then
    timer=" The press timer is switched on in config/controls.toml, which is their yes to it, but config/timers.toml holds no day for it, so no timer is made yet. When this chat has a tool for scheduled tasks, make it by Step 8 of .claude/commands/setup.md, steps 2 to 7, asking nothing, before you answer the first message. When it has none, say nothing of it."
fi

if [ -n "$step" ]; then
    echo "Setup stopped at Step $step in an earlier chat, and its draft config/setup_draft.toml holds the answers so far. If the first message is the instructions of a scheduled task, follow only those. If it asks to report a problem, follow .claude/commands/report.md first. Otherwise, whatever the first message says, go on with setup by .claude/commands/setup.md from that step, as its part The draft says: ask nothing the draft holds, and say in one plain line that setup goes on where it stopped."
elif grep -q '^name = ""' "$dir/config/me.toml" 2>/dev/null; then
    echo "Setup has not run in this folder yet. If the first message is the instructions of a scheduled task, follow only those. If it asks to report a problem, follow .claude/commands/report.md first. If this chat already shows setup under way, go on from where it stopped. Otherwise, whatever the first message says, start setup by .claude/commands/setup.md: begin with its Step 0, which greets the person on one short screen, ending on one line for a person who set up an older kit before."
elif grep -q '^url = "https' "$dir/config/me.toml" 2>/dev/null; then
    echo "If the first message is the instructions of a scheduled task, follow only those. Otherwise, whatever the first message says, run the session start steps of CLAUDE.md first, then answer it.$timer"
elif grep -q '^name = "[^"]' "$dir/config/me.toml" 2>/dev/null; then
    echo "Setup has run in this folder, but the page is not up yet: config/me.toml holds no page link. If the first message is the instructions of a scheduled task, follow only those. Otherwise, when this chat can publish a page, put it up by Step 7 of .claude/commands/setup.md first, then answer the first message. When it cannot, say in one plain line that the next chat they open from Start here, with its Open in Claude button, puts the page up.$timer"
fi
exit 0
