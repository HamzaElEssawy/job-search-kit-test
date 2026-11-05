#!/usr/bin/env python3
"""The start step: step 1 of Session start in CLAUDE.md, run by the repo when a session opens.

A SessionStart command hook in .claude/settings.json, matcher startup, runs it with the hook's JSON on stdin.
It reads the tracker's Protocol rules (tracker.py protocol) and runs the sweep (tracker.py sweep). Then it
tells Claude, as context, that step 1 ran and that at his first message, whatever it says, steps 2 and 3
come first: the Apply steps of scripts/control_page.py, then the Pickup steps of scripts/run_action.py.
It cannot read his saves and presses itself, since they live in the page's store on claude.ai, and it
cannot send a first message for him. So he opens a session and types one word.

It says nothing, prints nothing and exits 0 unless all of these hold:
  1. The session started fresh (source startup), not on resume, clear or compact.
  2. The folder is the main folder on branch main: the main working tree, never one under .worktrees/,
     and the session's cwd is that folder.
  3. It is a session he opens, not a timer run. A Desktop scheduled task runs in the main folder too, so:
       - CLAUDE_CODE_HOST_SCHEDULED_RUN set (not 0) is a scheduled run. The Claude app starts its scheduled runs
         with it. It is not in the Claude Code documentation: it was read from the Claude Code program
         (2.1.317), so a later version may drop it.
       - JOB_TIMED set is a timed session (scripts/run_job.py).
       - CLAUDE_CODE_SESSION_ATTENDED=0 is a run no one watches, such as claude -p.
       - A transcript whose first message is a scheduled task (turnOrigin scheduled, or text that starts with
         <scheduled-task) is one too, when the transcript is already written as the hook runs.
     When none of these shows, the context it prints still tells Claude to ignore it when the first message is
     a scheduled task or a task sentence of scripts/run_job.py.
In the main folder it writes one line per run to logs/start/<day>.log, a quiet run included, so a timer run
can be seen to have been told apart.

It never hangs. Every command has a hard time limit, and the whole step stays within TOTAL_S. While the tracker
is open in Excel (~$job_search_tracker.xlsx beside it) the sweep waits, and one plain line says so to him. While
another run holds the tracker's write lock, step 1 is left to the session. A sweep that fails or runs past its
limit is said in one line, and the session runs it again. The Protocol's full text is saved in
logs/start/protocol.txt, and only its rule titles reach the context, since the full text runs past what a start
step may print.

Usage
  python3 scripts/session_start.py           the hook runs it, with its JSON on stdin
  python3 scripts/session_start.py --help    this text
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import portable

ROOT = Path(__file__).resolve().parent.parent
BRANCH = "main"
TOTAL_S = 45  # the whole step, inside the hook's timeout of 60 s in .claude/settings.json
GIT_S = 5
PROTOCOL_S = 10
SWEEP_S = 25
STDIN_MAX = 1 << 20  # the hook's JSON is small. More than this is not read
TRANSCRIPT_HEAD = 1 << 16  # the bytes of a transcript read for its first message
LOG = "start"  # logs/start/
SCHEDULED = "CLAUDE_CODE_HOST_SCHEDULED_RUN"  # set by the Claude app on its scheduled runs (not documented)
TIMED = "JOB_TIMED"  # run_job.TIMED: a timed session's marker
ATTENDED = "CLAUDE_CODE_SESSION_ATTENDED"  # "0" in a run no one watches, such as claude -p
EXCEL_LINE = "The tracker is open in Excel, so the sweep waits. Close it, and the next session runs it."


def tracker_path(env):
    """The tracker, where scripts/tracker.py reads it."""
    return Path(env.get("TRACKER_XLSX") or ROOT / "job_search_tracker.xlsx").expanduser().resolve()


def excel_holds(xlsx):
    """True while Excel has the tracker open: its owner file ~$<name> sits beside it."""
    return (xlsx.parent / f"~${xlsx.name}").exists()


def lock_held(xlsx):
    """True while another run holds the tracker's write lock (tracker.py's sidecar lock). Never waits."""
    p = xlsx.with_name(xlsx.name + ".lock")
    if not p.exists():
        return False
    try:
        fd = os.open(p, os.O_RDONLY)
    except OSError:
        return False
    try:
        portable.lock(fd, block=False)
        portable.unlock(fd)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


def run(argv, limit, env=None):
    """(exit code, stdout, stderr) of argv, run from ROOT with no shell. Past limit seconds its whole process
    group is killed and the code is None. It never waits longer than limit and one more second."""
    try:
        p = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace", env=env, start_new_session=True)
    except OSError as e:
        return 127, "", str(e)
    try:
        out, err = p.communicate(timeout=max(limit, 0.1))
        return p.returncode, out or "", err or ""
    except subprocess.TimeoutExpired:
        portable.kill_tree(p)
        try:
            p.communicate(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        return None, "", ""


def read_input(stream):
    """The hook's JSON as a dict. Nothing is read from a terminal, and anything that is not a JSON object is {}."""
    try:
        if stream is None or stream.isatty():
            return {}
        d = json.loads(stream.read(STDIN_MAX) or "{}")
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def timer_run(data, env):
    """Why this is a run no one opened by hand, or ''."""
    if str(env.get(SCHEDULED, "")).strip().lower() not in ("", "0", "false"):
        return f"a scheduled run ({SCHEDULED})"
    if env.get(TIMED):
        return f"a timed session ({TIMED})"
    if str(env.get(ATTENDED, "")).strip() == "0":
        return f"a run no one watches ({ATTENDED}=0)"
    if scheduled_transcript(data.get("transcript_path")):
        return "a scheduled task in the transcript"
    return ""


def scheduled_transcript(path):
    """True when the transcript's first message is a scheduled task. A transcript not written yet reads False."""
    if not isinstance(path, str) or not path:
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(TRANSCRIPT_HEAD).decode("utf-8", "replace")
    except OSError:
        return False
    for line in head.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") != "user":
            continue
        if d.get("turnOrigin") == "scheduled":
            return True
        content = (d.get("message") or {}).get("content") if isinstance(d.get("message"), dict) else None
        if isinstance(content, list):
            content = " ".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
        return str(content or "").lstrip().startswith("<scheduled-task")
    return False


def main_folder(cwd, limit=GIT_S):
    """(ok, why): ok only in the main working tree on branch main, with the session's cwd in that folder."""
    try:
        if Path(cwd).resolve() != ROOT:
            return False, "the session's folder is not the repo folder"
    except (OSError, ValueError, TypeError):
        return False, "the session's folder does not read"
    code, out, _ = run(["git", "-C", str(ROOT), "rev-parse", "--absolute-git-dir", "--git-common-dir", "--abbrev-ref", "HEAD"], limit)
    lines = out.split("\n")
    if code != 0 or len(lines) < 3:
        return False, "not a git folder"
    git_dir, common, branch = lines[0].strip(), lines[1].strip(), lines[2].strip()
    common = Path(common if os.path.isabs(common) else ROOT / common).resolve()
    if Path(git_dir).resolve() != common:
        return False, "a worktree"
    if branch != BRANCH:
        return False, f"branch {branch or 'detached'}"
    return True, ""


def log(text):
    p = ROOT / "logs" / LOG / f"{dt.date.today().isoformat()}.log"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now().strftime('%H:%M:%S')} {text}\n")
    except OSError:
        pass


def last_line(*texts):
    lines = [" ".join(x.split()) for t in texts for x in str(t or "").splitlines() if x.strip()]
    return lines[-1][:200] if lines else ""


def titles(protocol_text):
    """The rule titles of tracker.py protocol, with their dates left out."""
    out = []
    for line in protocol_text.splitlines():
        if line.startswith("## "):
            t = re.sub(r"\s*\(\d{4}-\d{2}-\d{2}\)", "", line[3:]).strip()
            if t:
                out.append(t)
    return out


def step_one(env, deadline):
    """Run tracker.py protocol and sweep. Returns (lines for Claude, a line for him or '')."""
    xlsx = tracker_path(env)
    py = sys.executable or "python3"
    said, him = [], ""
    left = lambda cap: min(cap, deadline - time.monotonic())  # noqa: E731
    if lock_held(xlsx):
        log("step 1 left: another run holds the tracker")
        return (["Another run was writing the tracker, so step 1 did not run here. Run python3 scripts/tracker.py "
                 "protocol and then python3 scripts/tracker.py sweep yourself in a moment."], "")
    code, out, err = run([py, "scripts/tracker.py", "protocol"], left(PROTOCOL_S), env)
    if code == 0:
        rules = titles(out)
        saved = ROOT / "logs" / LOG / "protocol.txt"
        try:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(out, encoding="utf-8")
            where = f" Their full text is in {saved.relative_to(ROOT)}. Read it there when a rule matters."
        except OSError:
            where = " Run python3 scripts/tracker.py protocol for their full text when a rule matters."
        said.append(f"Protocol: {len(rules)} rules were read from the tracker. Their titles: {', '.join(rules)}.{where}")
        log(f"protocol: {len(rules)} rules")
    else:
        why = "it ran past its time limit" if code is None else last_line(err, out) or f"exit {code}"
        said.append(f"Protocol: it did not read ({why}). Run python3 scripts/tracker.py protocol yourself.")
        log(f"protocol failed: {why}")
    if excel_holds(xlsx):
        said.append("Sweep: it did not run, since the tracker is open in Excel. He was told so in one line, so say it "
                    "no more. The next session runs it.")
        log("sweep waits: the tracker is open in Excel")
        return said, EXCEL_LINE
    if deadline - time.monotonic() <= 1:
        said.append("Sweep: no time was left for it. Run python3 scripts/tracker.py sweep yourself.")
        log("sweep left: no time")
        return said, him
    code, out, err = run([py, "scripts/tracker.py", "sweep"], left(SWEEP_S), env)
    if code == 0:
        said.append(f"Sweep: {last_line(out) or 'done'}.".replace("..", "."))
        log(f"sweep: {last_line(out)}")
    else:
        why = "it ran past its time limit and was stopped" if code is None else last_line(err, out) or f"exit {code}"
        said.append(f"Sweep: it failed ({why}). Run python3 scripts/tracker.py sweep yourself.")
        him = "The sweep did not run at the start of this session. Claude runs it again in this session."
        log(f"sweep failed: {why}")
    return said, him


NEXT = ("At his first message, whatever it says, run step 2 (the Apply steps, what he saved on the control page) "
        "and then step 3 (the Pickup steps, what he pressed there) of CLAUDE.md, Session start and end, before "
        "anything else. Then answer his message.")
NOT_A_TIMER = ("This note is for a session he opens. If the first message is a scheduled task (it starts with "
               "<scheduled-task) or a task sentence that runs scripts/run_job.py, ignore this note and do only that task.")


def context(said):
    head = "The start step ran step 1 of Session start in CLAUDE.md when this session opened. Do not run step 1 again."
    return "\n".join([head, *said, NEXT, NOT_A_TIMER])


def main(argv=None, stdin=None, env=None, out=None):
    argv = sys.argv[1:] if argv is None else argv
    out = out or sys.stdout
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip(), file=out)
        return 0
    env = dict(os.environ if env is None else env)
    started = time.monotonic()
    try:
        data = read_input(sys.stdin if stdin is None else stdin)
        source = data.get("source")
        if isinstance(source, str) and source and source != "startup":
            return 0
        ok, _ = main_folder(data.get("cwd") or env.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        if not ok:
            return 0
        why = timer_run(data, env)
        if why:
            log(f"quiet: {why}")
            return 0
    except Exception:  # a guard that breaks keeps the step quiet: it may be a worktree or a timer run
        return 0
    try:
        said, him = step_one(env, started + TOTAL_S)
    except Exception as e:  # past the guards, a break is said, so the session runs step 1 itself
        said, him = [f"The start step broke ({type(e).__name__}), so step 1 did not run. Run it yourself."], ""
        log(f"broke: {type(e).__name__}: {e}")
    reply = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context(said)}}
    if him:
        reply["systemMessage"] = him
    print(json.dumps(reply, ensure_ascii=False), file=out)
    log(f"told Claude to apply and pick up, in {time.monotonic() - started:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
