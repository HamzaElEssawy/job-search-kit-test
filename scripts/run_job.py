#!/usr/bin/env python3
"""Run one named job of the job search. A Desktop scheduled task calls it on a timer.

Usage
  python3 scripts/run_job.py <job>          run it now, when [schedule] and the job's own switch are on
  python3 scripts/run_job.py <job> --now    a press on the control page: the same run, the timer switches left out
  python3 scripts/run_job.py list           every job, its switches, its timer and its last log line
  python3 scripts/run_job.py task <job>     print the sentence that makes the job's Desktop scheduled task

A run checks, in order:
  1. schedule.enabled and schedule.<job>.enabled in config/controls.toml are both true.
     Off is not an error: the run logs "off" and exits 0. --now skips this one check, since those
     switches stop a timer and a press is his hand. A run with --now that cannot start exits 1.
  2. A job that writes the tracker or the repo runs only from the main folder on branch main,
     never from a worktree under .worktrees/ (canon and the tracker are written on main only).
  3. One run of a job at a time: logs/<job>/.lock is taken without waiting, a second run logs and exits.
Then each step runs from the repo folder. Its output, exit code and time go to
logs/<job>/<YYYY-MM-DD>.log, appended. A step that fails stops the job. The last line printed
says what came of the job in the last step's own words, so a press and a timer both report it.

The tracker lock is not held for the whole run. Every write goes through
scripts/tracker.py, which holds it from load to save. Holding it here as well would
block the job's own tracker.py calls and his session's writes until the job ends.

The timer is a local Desktop scheduled task in the Claude app (Code tab, Scheduled).
The app holds its time, its pause and its run history. It is made only after his yes
to that exact job and time, from the sentence "task <job>" prints. A job's made is the day
he made its task. Until then the control page says the job has no timer. The session that
retires the job's Setup card writes made here.

A job with follow has no steps here. Its Desktop task runs a Claude session that runs this
script first. The run checks the switches, the main folder and the lock as above, logs the
run, and prints that the session follows the steps the job names, or that it is off. The
apply job is one: each hour a session follows the Apply steps of scripts/control_page.py.
The lock above is let go when this script ends, so the steps hold a lease of their own,
logs/<job>/lease.json. control_page.py takes it for the read folder of one run and gives it
back when that run ends. While another run holds it, this script prints that the run is
skipped. A lease runs out after LEASE_S, or after the time its holder asked for, so a session
that died never blocks the next one. scripts/run_action.py asks for 3 hours while a Claude
action runs. A follow job also stands aside for a session open in this folder: session_open()
reads ~/.claude/sessions/*.json, skips a file for another folder or for a process that ended,
and the run prints that the job left it for that session. A file that could be this folder's
and cannot be read counts as open, and the run says so. A timed session sets JOB_TIMED=1 on its
commands, so scripts/run_action.py refuses to run what he queued there, except the pickup job.

The pickup job follows the Pickup steps of scripts/run_action.py with check F --timer. It plans only
the actions whose timer_ok is true in config/actions.toml, so Build and anything in Chrome still wait
for a session he opens. It shares the apply job's lease, since run_action.py takes that one, and it
stands aside for an open session, which runs the same steps itself. It is off until his yes on the card
Let presses run on a timer. The diagnose job follows the diagnose action's prompt each Monday: the findings, then
the advice about him (scripts/advice.py). It writes only logs/diagnose and logs/advice, so it runs even while a
session is open.
"""
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import portable
from controls import get as control, ControlsError

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
PY = "{python}"  # replaced by the interpreter that runs this script
LEASE_S = 45 * 60  # how long one run of a follow job's steps may hold its lease
NO_TIMER = "No timer yet. It is made from its Setup card after your yes."
SESSIONS = Path.home() / ".claude" / "sessions"  # one file per Claude session, private to the app
SESSION_FRESH_S = 15 * 60  # an idle session seen this recently still counts as open
TIMED = "JOB_TIMED"  # set on a timed session's commands, so it runs nothing he queued
RUNS_NOW = "Opus at xhigh until you set Haiku in the Claude app"

# Each job: what it does, its steps (argv lists run from ROOT), whether it writes the
# tracker, a time limit per step in seconds, its Desktop task name, the time he said
# yes to, the model its task sentence asks for, what its task really runs today and made,
# the day he made the task. After the task is made, the app holds the live time. A job
# with follow names the steps its session follows instead, and main_only keeps it to the
# main folder. A follow job with lease checks another job's lease, and one with alone never stands aside for
# an open session. replies joined on his answer Each morning on card e48, 5 Nov.
JOBS = {
    "sweep": {
        "what": "Sent roles with no news for the days you set move to No response and the Archive sheet",
        "steps": [[PY, "scripts/tracker.py", "sweep"]],
        "writes_tracker": True,
        "timeout": 300,
        "task": "job-search-sweep",
        "when": "daily at 08:30",
        "model": "Haiku",
        "runs_now": RUNS_NOW,
    },
    "find": {
        "what": "Reads the company boards that need no sign-in and adds new roles to Radar, with no duplicates",
        "steps": [[PY, "scripts/find.py", "run"]],
        "writes_tracker": True,
        "timeout": 600,
        "task": "job-search-find",
        "when": "daily at 08:45",
        "model": "Haiku",
        "runs_now": RUNS_NOW,
    },
    "apply": {
        "what": "Applies what you saved on this page, each hour: switch flips, your calls, profile changes and setup ticks",
        "steps": [],
        "follow": "scripts/control_page.py, section Apply",
        "writes_tracker": False,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-apply",
        "when": "hourly",
        "model": "Sonnet",
        "runs_now": "No task yet. A Desktop task runs Opus at xhigh until its model is set in the Claude app",
    },
    "pickup": {
        "what": "Runs what you pressed that needs no Chrome, every 3 hours: Judge, Pass, Add a role, Diagnose, Read replies and Prep",
        "steps": [],
        "follow": "scripts/run_action.py, section Pickup",
        "lease": "apply",  # run_action.py holds the apply job's lease from check to finish
        "writes_tracker": True,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-pickup",
        "when": "every 3 hours from 08:00 to 22:00",
        "model": "Sonnet",
        "runs_now": "Opus at xhigh until you set Sonnet in the Claude app",
    },
    "diagnose": {
        "what": "Each Monday reads the week and writes 3 to 7 findings on the work, the writing and the personalisation, then 3 to 8 advice cards about you",
        "steps": [],
        "follow": "the prompt of the diagnose action in config/actions.toml",
        "alone": True,  # it writes only logs/diagnose and logs/advice, so it never stands aside for an open session
        "writes_tracker": False,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-diagnose",
        "when": "weekly on Monday at 08:00",
        "model": "Sonnet",
        "runs_now": "Opus at xhigh until you set Sonnet in the Claude app",
    },
    "replies": {
        "what": "Reads your hiring mail each morning, read only, and logs replies, rooms and rejections on your roles",
        "steps": [],
        "follow": ".claude/commands/replies.md",
        "writes_tracker": True,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-replies",
        "when": "daily at 07:30",
        "model": "Sonnet",
        "runs_now": "No task yet. A Desktop task runs Opus at xhigh until its model is set in the Claude app",
    },
}


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_path(job):
    return LOGS / job / f"{dt.date.today().isoformat()}.log"


def log(job, text):
    p = log_path(job)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(text if text.endswith("\n") else text + "\n")


def switched_on(job):
    """(on, reason). A job with no table of its own in [schedule] is off."""
    if control("schedule.enabled", bool) is not True:
        return False, "schedule.enabled is false"
    try:
        on = control(f"schedule.{job}.enabled", bool)
    except ControlsError:
        return False, f"[schedule.{job}] has no enabled switch"
    return (True, "") if on else (False, f"schedule.{job}.enabled is false")


def git(*args):
    if not portable.has_git(ROOT):
        return None
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    return r.stdout.strip() if r.returncode == 0 else None


def main_folder():
    """(ok, reason). True only in the main working tree with branch main checked out."""
    git_dir, common = git("rev-parse", "--absolute-git-dir"), git("rev-parse", "--git-common-dir")
    if git_dir is None or common is None:
        return False, f"{ROOT} is not a git folder"
    common = Path(common if os.path.isabs(common) else ROOT / common).resolve()
    if Path(git_dir).resolve() != common:
        return False, f"{ROOT} is a worktree, the tracker is written from the main folder only"
    branch = git("branch", "--show-current")
    if branch != "main":
        return False, f"branch is {branch or 'detached'}, the tracker is written on main only"
    return True, ""


def take_lock(job):
    """An open file holding the job's lock, or None when another run holds it."""
    p = LOGS / job / ".lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    f = open(p, "a", encoding="utf-8")
    try:
        portable.lock(f, block=False)
    except BlockingIOError:
        f.close()
        return None
    return f


def lease_path(job):
    return LOGS / job / "lease.json"


def _held_for(d):
    return d["hold"] if isinstance(d.get("hold"), (int, float)) else LEASE_S


def _lease(job):
    """The lease on the job's steps while it is live, or None."""
    try:
        d = json.loads(lease_path(job).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("t"), (int, float)) or not isinstance(d.get("holder"), str):
        return None
    return d if time.time() - d["t"] < _held_for(d) else None


def lease_line(job, d):
    end = dt.datetime.fromtimestamp(d["t"] + _held_for(d)).strftime("%H:%M")
    return (f"another {job} run holds its lease since {d.get('since', '?')}, for {d['holder']}. "
            f"If no session is applying, the lease runs out at {end}")


def take_lease(job, holder, hold_s=LEASE_S):
    """(True, "") when holder now holds the lease on the job's steps, (False, why) when another
    run holds a live one. The same holder takes it again and its time starts over, for hold_s."""
    p = lease_path(job)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(LOGS / job / ".lease.lock", "a", encoding="utf-8") as f:
        portable.lock(f)
        try:
            d = _lease(job)
            if d and d["holder"] != holder:
                return False, lease_line(job, d)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({"holder": holder, "t": time.time(), "since": now(), "hold": hold_s}), encoding="utf-8")
            os.replace(tmp, p)
        finally:
            portable.unlock(f)
    return True, ""


def give_lease(job, holder):
    """Give the lease back when holder holds it. True when it did."""
    p = lease_path(job)
    if not p.parent.exists():
        return False
    with open(LOGS / job / ".lease.lock", "a", encoding="utf-8") as f:
        portable.lock(f)
        try:
            d = _lease(job)
            if not d or d["holder"] != holder:
                return False
            p.unlink(missing_ok=True)
        finally:
            portable.unlock(f)
    return True


def main_only(spec):
    """Whether the job runs from the main folder on main only."""
    return bool(spec.get("writes_tracker") or spec.get("main_only"))


def argv_for(step):
    return [sys.executable if a == PY else a for a in step]


def rel(p):
    try:
        return str(Path(p).relative_to(ROOT))
    except ValueError:
        return str(p)


def _self_and_parents():
    """This process and every process above it, since a session runs a command through a shell."""
    pids, pid = {os.getpid()}, os.getppid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        pid = portable.parent_pid(pid)
        if pid is None:  # unknown stops the walk, so this run's own session counts as open and a timer gives way
            break
    return pids


def _same_process(pid, started):
    """Whether pid is alive and is the process a session file names. A reused pid has another start
    time. A file with no procStart, or a start time ps does not give, is taken at its pid."""
    if not portable.pid_alive(pid):
        return False
    if not isinstance(started, str) or not started.strip():
        return True
    now_started = portable.started(pid)  # None, as on Windows, keeps the pid, so a live session counts as open
    return not now_started or now_started == " ".join(started.split())


def session_open():
    """(open, reason). Open when another live Claude session has this folder as its cwd and is busy
    or was updated in the last SESSION_FRESH_S. The files are private to the app, so one this cannot
    read counts as open and the reason names it."""
    files = sorted(SESSIONS.glob("*.json")) if SESSIONS.is_dir() else []
    mine, seen = None, time.time() * 1000
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            cwd, pid = d.get("cwd", str(ROOT)), d.get("pid")  # a missing one could be this folder's
            if isinstance(cwd, str) and not portable.same_path(cwd, ROOT):
                continue
            if isinstance(pid, int) and not _same_process(pid, d.get("procStart")):
                continue
            status, updated = d["status"], d["updatedAt"]
            if not isinstance(pid, int) or not isinstance(cwd, str) or not isinstance(status, str) \
                    or not isinstance(updated, (int, float)):
                raise ValueError("a field has the wrong type")
        except FileNotFoundError:
            continue  # the session ended while this read the folder
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            return True, f"{f.name} could not be read ({type(e).__name__}), so it counts as open"
        mine = _self_and_parents() if mine is None else mine
        if pid in mine:
            continue
        if status == "busy" or seen - updated <= SESSION_FRESH_S * 1000:
            return True, f"session {pid} is {status}"
    return False, ""


def run(job, by_hand=False):
    """by_hand is a press on the control page: the timer switches do not apply, and a run that cannot
    start exits 1, so the page shows it as failed and never as done."""
    spec = JOBS[job]
    log(job, f"\n== {now()} {job} start, pid {os.getpid()}")
    try:
        on, why = (True, "") if by_hand else switched_on(job)
    except ControlsError as e:
        log(job, f"refused: {e}")
        print(f"{job}: refused, {e}", file=sys.stderr)
        return 1
    if not on:
        log(job, f"off: {why}. Nothing ran.")
        print(f"{job}: off ({why}), nothing ran")
        return 0
    if main_only(spec):
        ok, why = main_folder()
        if not ok:
            log(job, f"refused: {why}")
            print(f"{job}: refused, {why}", file=sys.stderr)
            return 1
    lock = take_lock(job)
    if lock is None:
        log(job, "skipped: another run of this job holds its lock")
        print(f"{job}: another run is still going, skipped")
        return 1 if by_hand else 0
    try:
        if spec.get("follow"):
            held = _lease(spec.get("lease", job))
            if held:
                log(job, f"skipped: {lease_line(spec.get('lease', job), held)}")
                print(f"{job}: another run is still going, skipped")
                return 0
            is_open, why = (False, "") if spec.get("alone") else session_open()
            if is_open:
                log(job, f"skipped: {why}")
                print(f"{job}: a session is open in the main folder, left for it. {why}.")
                return 0
            log(job, f"== {now()} {job} on, its session follows {spec['follow']}")
            print(f"{job}: on. Follow the steps in {spec['follow']}.")
            return 0
        said = ""
        for step in spec["steps"]:
            argv = argv_for(step)
            log(job, f"$ {shlex.join(argv)}")
            start = time.monotonic()
            try:
                r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=spec["timeout"])
            except subprocess.TimeoutExpired:
                log(job, f"timed out after {spec['timeout']} s, the job stops here")
                return 1
            out = (r.stdout or "") + (r.stderr or "")
            if out.strip():
                log(job, out)
                said = next((" ".join(x.split()) for x in reversed((r.stdout or out).splitlines()) if x.strip()), said)
            log(job, f"exit {r.returncode} after {time.monotonic() - start:.1f} s")
            if r.returncode != 0:
                log(job, f"== {now()} {job} failed")
                print(f"{job}: step failed, see {rel(log_path(job))}", file=sys.stderr)
                return r.returncode
        log(job, f"== {now()} {job} done")
        print(f"{job}: done. {said}" if said else f"{job}: done, nothing to report.")
        return 0
    finally:
        portable.unlock(lock)
        lock.close()


def task(job):
    """The sentence that makes the job's local Desktop scheduled task."""
    spec = JOBS[job]
    head = (f"Create a local scheduled task named {spec['task']} that runs only on this computer, "
            f"{spec['when']}, in the folder {ROOT}, not in a worktree, in auto mode with the "
            f"{spec.get('model', 'Haiku')} model. ")
    gate = (f"Its instructions: Run `python3 scripts/run_job.py {job}` from this folder. If the line it "
            f"prints does not start with `{job}: on.`, reply with that line and stop. ")
    if job == "pickup":
        return head + gate + (f"Otherwise follow the Pickup steps of scripts/run_action.py, with {TIMED}=1 in front of every "
                              f"command of that script, and run its check as `check F --timer`. When check prints No action waits. "
                              f"or Nothing else runs until then., send the batch it printed before that line, if any, then reply with that line "
                              f"and stop at once. Run only the lines of "
                              f"its plan. Never open Chrome, never submit a form, never push and never send anything to a company "
                              f"or to anyone. Commit only the files this run changed. Reply with one line per action.")
    if job == "diagnose":
        return head + gate + ("Otherwise do the weekly diagnosis by the prompt of the diagnose action in config/actions.toml: "
                              "run `python3 scripts/diagnose.py facts`, read the week, and write 3 to 7 findings with "
                              "`python3 scripts/diagnose.py write <file>`, then run `python3 scripts/advice.py facts` and write "
                              "3 to 8 advice cards with `python3 scripts/advice.py write <file>`. Change no other file, make no "
                              "commit, never push and never send anything. Reply with one line per finding and one per card.")
    if job == "replies":
        return head + gate + ("Otherwise run /replies by .claude/commands/replies.md, read only: never send, draft, label, move "
                              "or delete a mail. Write the tracker only through scripts/tracker.py. Ask nothing in chat: a mail it "
                              "cannot place waits on the control page as Which role is this?. Commit only the files this run changed, "
                              "never push and never send anything to a company or to anyone. Then build and publish the control page "
                              "as the docstring of scripts/control_page.py says. Reply with one line of what the read found.")
    if spec.get("follow"):
        return head + (f"Its instructions: Run `python3 scripts/run_job.py {job}` from this folder. If the line it "
                       f"prints does not start with `{job}: on.`, reply with that line and stop. Otherwise follow the steps "
                       f"in {spec['follow']}, exactly, running its marks and apply steps as `marks --timer` and `apply --timer`, "
                       f"so a change to a part or to canon waits for a session you open. Do not run the Pickup steps of "
                       f"scripts/run_action.py, and put {TIMED}=1 in front of any command of that script. "
                       f"Commit only the files this run changed. "
                       f"Never push and never send anything to a company. Reply with one line of what changed.")
    return head + (f"Its instructions: Run `python3 scripts/run_job.py {job}` from this folder and reply with the "
                   f"last line it prints. Run no other command, edit no file and make no commit.")


def last_run(job):
    """The job's last run as he reads it: "30 Oct 08:54, done", from the log's marked lines."""
    logs = sorted((LOGS / job).glob("????-??-??.log"))
    if not logs:
        return "Never ran"
    text = [s.strip() for s in logs[-1].read_text(encoding="utf-8").splitlines() if s.strip()]
    day = portable.day(dt.date.fromisoformat(logs[-1].stem))
    last = text[-1] if text else ""
    if last.startswith("off:"):
        return f"{day}, off, nothing ran"
    if last.startswith("skipped:"):
        return f"{day}, skipped"
    if last.startswith("refused:"):
        return f"{day}, refused"
    for line in reversed(text):
        m = re.match(rf"== \d{{4}}-\d{{2}}-\d{{2}} (\d{{2}}:\d{{2}}):\d{{2}} {re.escape(job)} (\w+)", line)
        if m:
            return f"{day} {m.group(1)}, {m.group(2)}"
    return f"{day}, no end written"


def last_line(job):
    logs = sorted((LOGS / job).glob("????-??-??.log"))
    if not logs:
        return "never ran"
    text = [s for s in logs[-1].read_text(encoding="utf-8").splitlines() if s.strip()]
    return f"{logs[-1].stem}: {text[-1]}" if text else f"{logs[-1].stem}: empty"


def jobs_state():
    """One dict per job, for list and for the Settings tab of the control page."""
    out = []
    for job, spec in JOBS.items():
        on, why = switched_on(job)
        out.append({"job": job, "what": spec["what"], "runs": "yes" if on else f"no, {why}",
                    "timer": f"Desktop scheduled task {spec['task']}, {spec['when']}" if spec.get("made") else NO_TIMER,
                    "runs_now": spec.get("runs_now", ""), "last": last_line(job), "last_run": last_run(job)})
    return out


def cmd_list():
    print(f"schedule.enabled = {'true' if control('schedule.enabled', bool) else 'false'}")
    print(f"note: {control('schedule.note', str)}")
    for j in jobs_state():
        print(f"\n{j['job']}: {j['what']}")
        print(f"  runs: {j['runs']}")
        print(f"  timer: {j['timer']}")
        print(f"  last: {j['last']}")
    return 0


def usage(msg):
    print(f"run_job.py: {msg}\n\n{__doc__.strip()}", file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        return usage("no job given")
    if argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    if argv == ["list"]:
        return cmd_list()
    if len(argv) == 2 and argv[0] == "task":
        if argv[1] not in JOBS:
            return usage(f"unknown job: {argv[1]}. Jobs: {', '.join(JOBS)}")
        ok, why = main_folder() if main_only(JOBS[argv[1]]) else (True, "")
        if not ok:  # a task made from here would run in this folder
            print(f"{argv[1]}: {why}. Run this from the main folder.", file=sys.stderr)
            return 1
        print(task(argv[1]))
        return 0
    if len(argv) == 1 and argv[0] in JOBS:
        return run(argv[0])
    if len(argv) == 2 and argv[1] == "--now" and argv[0] in JOBS and not JOBS[argv[0]].get("follow"):
        return run(argv[0], by_hand=True)
    return usage(f"unknown job or command: {' '.join(argv)}. Jobs: {', '.join(JOBS)}")


if __name__ == "__main__":
    sys.exit(main())
