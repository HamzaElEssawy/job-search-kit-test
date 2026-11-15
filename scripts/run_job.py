#!/usr/bin/env python3
"""Run one named job of the job search. One Desktop scheduled task, the press timer, runs them on a timer.

Usage
  python3 scripts/run_job.py <job>               run it now, when [schedule] and the job's own switch are on
  python3 scripts/run_job.py <job> --now         a press on the control page: the same run, the timer switches left out
  python3 scripts/run_job.py list                every job, its switches, its timer, its model and its last log line
  python3 scripts/run_job.py task <job>          print the sentence that makes the job's Desktop scheduled task
  python3 scripts/run_job.py daily               run the daily jobs, sweep then find, once a day each
  python3 scripts/run_job.py model <job> <name>  log the model a timed run runs on, in the job's log of today
  python3 scripts/run_job.py made <job> [day]    record the day the job's timer was made, YYYY-MM-DD, today by default
  python3 scripts/run_job.py on <job>           turn on the switches the job's timer yes turns on (yes_switches)

One timer. The press timer is the pickup job, the Desktop task job-search-pickup. Every other job rides on it
(ride in JOBS) and needs no task of its own:
  - sweep and find are plain Python, so they need no model. The gate below starts them once a day.
  - the morning mail read (replies) and the Monday read (diagnose) are due lines the Pickup steps of
    scripts/run_action.py plan for the press timer's session, after 07:00 and on Monday.
  - what he saves on the page (apply) runs first in each run of the press timer, when its switch is on.
So once the three old tasks are paused (improvement i16), the press timer's session is the only one that uses
his Claude plan, and its model is the one to set. Until then each starts a Claude session of its own when it
fires, even one that finds its job done and runs nothing.
task on a riding job prints one line saying so, and exits 1. Its made day and the sentence task() writes at
task_when stay as the record of the task he made before. Those old tasks (job-search-sweep, job-search-find and
job-search-diagnose) run until a chat in the Claude app pauses them, and do no harm until then: a timer run of
sweep or find that finds a done run today in its log runs nothing and says it already ran, and a timer run of
diagnose that finds this week's read written in logs/diagnose/latest.json, or the press timer's Monday read
done or under way in logs/actions, runs nothing. A press always runs.

The gate. The press timer's instructions run `run_job.py pickup` first and go on only when its line starts with
"pickup: on.". Before its own switch and lease checks, the gate starts `run_job.py daily`
detached, in a session of its own, with no wait, when Pause all is off, this is the main folder on main, and
sweep or find is on with no done run today. A command a timed session runs is cut at 2 minutes, and the find
takes about 90 s, so the gate never holds it. So the daily jobs run even while another run holds the lease,
and never while Pause all is on. The gate still prints exactly one
line, in the same form as before. What the daily run prints goes to logs/daily, and each job logs its own run.

daily runs sweep, then find, each by its own switch, lock and log, and a failed one does not stop the next.
A failed run has no done line, so the next timer run tries it again. Then it commits job_search_tracker.xlsx by
its path, with a plain message such as "The daily jobs of 14 Nov: <the sweep's line>. <the find's line>.", only
when its runs changed the file and the file had no change of its own before they started. A git failure, such
as a merge in progress or an index lock, is logged in the jobs' logs and leaves the rows for the next chat. When
the commit finds the tracker already as the last commit holds it, the Pickup steps committed it first, and the log
says another run already committed the rows. A timer run of sweep or find on its own commits its rows the same
way. A press commits nothing, since the Pickup steps commit what a press changed.
A limit: the tracker is one file, and the commit takes it whole. Rows a press writes while the daily run works may
land in the daily run's commit, under its message. The other way round, the daily run's rows may land in the
commit of the Pickup steps, under theirs.

model. The Pickup steps ask a timed run to log its model first: one line "model: <name>, at <time>" in the
job's log of today. last_model reads the newest one, and the page shows it from the run itself. A run names its
own model rightly: on 14 Nov the model lines of the five runs from 13 Nov 17:10 to 14 Nov 17:09 matched the model
each run's own record names (tasks/T27/timer_runs_2026-11-14.json). A model line never starts with ==, so the last
run reads past it.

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
The app holds its time, its pause, its model and its run history. It is made only after his yes,
from the sentence "task pickup" prints. A job's made is the day he made its task, a line of [made] in
config/timers.toml that made <job> writes once the task is listed. It refuses a job that rides, a day after
today and a file that does not parse, and changes no other line. The code holds no made day, so a kit ships
the file with none (interface 2 of T27 session 5). Until the press timer's task is made, the control page
says no timer for it and for every job that rides on it. A file that does not read gives no made day, and
list says why.

A job with follow has no steps here. Its session runs this script first. The run checks the switches,
the main folder and the lock as above, logs the run, and prints that the session follows the steps the
job names, or that it is off. The lock above is let go when this script ends, so the steps hold a lease of
their own, logs/<job>/lease.json. control_page.py takes it for the read folder of one run and gives it
back when that run ends. While another run holds it, this script prints that the run is skipped. A lease
runs out after LEASE_S, or after the time its holder asked for, so a session that died never blocks the next
one. scripts/run_action.py asks for 3 hours while a Claude action runs. A follow job also stands aside for a
session open in this folder: session_open() reads ~/.claude/sessions/*.json, skips a file for another folder
or for a process that ended, and the run prints that the job left it for that session. A file that could be
this folder's and cannot be read counts as open, and the run says so. A timed session sets JOB_TIMED=1 on
its commands, so scripts/run_action.py refuses to run what he queued there, except the pickup job.

The pickup job follows the Pickup steps of scripts/run_action.py with check F --timer. It plans only the
actions whose timer_ok is true in config/actions.toml, so Build and anything in Chrome still wait for a
session he opens. It shares the apply job's lease, since run_action.py takes that one. It never stands aside
for an open chat: a chat runs his presses only at its first message, so a long chat would hold them for hours,
while the lease and the ledger already keep a chat and a timer run from running one press twice (13 Nov, T27
session 2). It is off until his yes on the card Let presses run on a timer. The diagnose job follows the diagnose action's prompt: the findings, then the advice about him
(scripts/advice.py). It writes only logs/diagnose and logs/advice, so it runs even while a session is open.
"""
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import time
import tomllib
import warnings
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
TIMERS = ROOT / "config" / "timers.toml"  # [made]: the day each timer was made, the owner's record. JOB_TIMERS reads a copy
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
EVERY = re.compile(r"every (\d{1,2}) hours? from (\d{2}):(\d{2}) to (\d{2}):(\d{2})")  # the press timer's time

# Each job: what it does, its steps (argv lists run from ROOT), whether it writes the
# tracker, a time limit per step in seconds, its Desktop task name, when it runs, the model its task
# sentence asks for and what it runs on today. made, the day he made its task, is read into JOBS from [made] of
# config/timers.toml at load (made_days), so the code holds no day of an owner's. A job with follow
# names the steps its session follows instead, and main_only keeps it to the main folder. A follow job
# with lease checks another job's lease, and one with alone never stands aside for an open session.
# A job with ride runs inside the press timer (the pickup job) and needs no task of its own: its made
# and task_when stay as the record of the task he made before, which runs until a chat in the Claude
# app pauses it. replies joined on his answer Each morning on card e48, 5 Nov. sweep, find, replies,
# diagnose and apply ride on the press timer since 13 Nov (task T27, session 2). uses is what a run of the job
# uses of the Claude plan, one of the closed list USES of scripts/usage_facts.py, by what it does: none for steps
# of plain Python, short for a session that may find nothing to do, long for one that reads and writes much.
RIDE_NOW = "The press timer's model, inside its run"
JOBS = {
    "sweep": {
        "uses": "none",
        "what": "Sent roles with no news for the days you set move to No response and the Archive sheet",
        "steps": [[PY, "scripts/tracker.py", "sweep"]],
        "writes_tracker": True,
        "timeout": 300,
        "task": "job-search-sweep",
        "ride": "pickup",
        "when": "daily, with the press timer's first run",
        "task_when": "daily at 08:30",
        "model": "Haiku",
        "runs_now": "No model of its own: it runs on your computer when the press timer starts it",
    },
    "find": {
        "uses": "none",
        "what": "Reads the company boards that need no sign-in and adds new roles to Radar, with no duplicates",
        "steps": [[PY, "scripts/find.py", "run"]],
        "writes_tracker": True,
        "timeout": 600,
        "task": "job-search-find",
        "ride": "pickup",
        "when": "daily, with the press timer's first run",
        "task_when": "daily at 08:45",
        "model": "Haiku",
        "runs_now": "No model of its own: it runs on your computer when the press timer starts it",
    },
    "apply": {
        "uses": "short",
        "what": "Applies what you saved on this page: switch flips, your calls, profile changes and setup ticks",
        "steps": [],
        "follow": "scripts/control_page.py, section Apply",
        "writes_tracker": False,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-apply",
        "ride": "pickup",
        "when": "with each run of the press timer",
        "task_when": "hourly",
        "model": "Sonnet",
        "runs_now": RIDE_NOW,
    },
    "pickup": {
        "uses": "short",
        "what": ("Runs what you pressed that needs no Chrome, on its timer: Judge, Pass, Save for later, Prepare me, "
                 "Read my mail now, Run the weekly read now and Write new advice. It also runs Mark no response and "
                 "Find roles once a day, Read my mail each morning, the weekly read each Monday, and Apply what you "
                 "saved when that switch is on"),
        "steps": [],
        "follow": "scripts/run_action.py, section Pickup",
        "lease": "apply",  # run_action.py holds the apply job's lease from check to finish
        "alone": True,  # a chat runs his presses only at its first message, and the lease keeps the two apart
        "writes_tracker": True,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-pickup",
        # its when and every are set at load (_load_timers): every from the switch schedule.pickup.every, when the time
        # it runs on, which is the time of [every] in config/timers.toml it was made with once it is made
        "model": "Sonnet",
        "runs_now": "your default model until you set Sonnet in the Claude app",
    },
    "diagnose": {
        "uses": "long",
        "what": "Each Monday reads the week and writes 3 to 7 findings on the work, the writing and the personalisation, then 3 to 8 advice cards about you",
        "steps": [],
        "follow": "the prompt of the diagnose action in config/actions.toml",
        "alone": True,  # it writes only logs/diagnose and logs/advice, so it never stands aside for an open session
        "writes_tracker": False,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-diagnose",
        "ride": "pickup",
        "week_record": "diagnose/latest.json",  # this week's read, written by scripts/diagnose.py: {"week", "made"}
        "due": "diag",  # the press timer's Monday read, a due line of scripts/run_action.py, also counts as this week's
        "when": "weekly on Monday, with the press timer",
        "task_when": "weekly on Monday at 08:00",
        "model": "Sonnet",
        "runs_now": RIDE_NOW,
    },
    "replies": {
        "uses": "long",
        "what": "Reads your hiring mail each morning, read only, and logs replies, rooms and rejections on your roles",
        "steps": [],
        "follow": ".claude/commands/replies.md",
        "writes_tracker": True,
        "main_only": True,
        "timeout": 0,
        "task": "job-search-replies",
        "ride": "pickup",
        "when": "daily after 07:00, with the press timer",
        "task_when": "daily at 07:30",
        "model": "Sonnet",
        "runs_now": RIDE_NOW,
    },
}
PICKUP = "pickup"  # the press timer: the one Desktop task the riding jobs run inside
DAILY = "daily"  # the run the gate starts, and its own folder under logs/ for what it prints
TRACKER_NAME = "job_search_tracker.xlsx"  # the tracker, committed by its path after the daily runs
ALREADY = "already:"  # the line of a timer run that found the job done, with the time it was done
MODEL_LINE = re.compile(r"^model: (.+), at (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})$")


def timers_path():
    return Path(os.environ.get("JOB_TIMERS") or TIMERS).expanduser().resolve()


def _is_day(s):
    """Whether s is a day as YYYY-MM-DD that exists."""
    if not isinstance(s, str) or not DAY.fullmatch(s):
        return False
    try:
        dt.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def every_problem(when):
    """Why a time of the press timer does not read, or "" when it does. It reads as every N hours from HH:MM to HH:MM,
    N from 1 to 24 and the window inside one day: the one form every reader of the time reads in full
    (map_work.cadence_h and _first_at, page_model._timer_at), so the page says its next run and its missed days."""
    m = EVERY.fullmatch(when) if isinstance(when, str) else None
    if not m:
        return "it must read as every N hours from HH:MM to HH:MM"
    start, end = int(m[2]) * 60 + int(m[3]), int(m[4]) * 60 + int(m[5])
    if not 1 <= int(m[1]) <= 24 or int(m[3]) > 59 or int(m[5]) > 59 or not 0 <= start < end <= 24 * 60:
        return "its hours must be 1 to 24, and its window must start before it ends, inside one day"
    return ""


def wanted_every():
    """(the time the switch schedule.pickup.every asks of the press timer, problem). A switch that does not read, or a
    time every_problem refuses, gives "" and why in one line, and nothing stops, so the gate keeps its one line."""
    try:
        when = control("schedule.pickup.every", str).strip()
    except ControlsError as e:
        return "", str(e)
    why = every_problem(when)
    return ("", f"schedule.pickup.every is {when!r}, and {why}") if why else (when, "")


def _name(p):
    p = Path(p)
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)


def _timers(p=None):
    """(the tables of config/timers.toml, problem). A file that is not there or does not parse gives none."""
    p = Path(p) if p else timers_path()
    try:
        d = tomllib.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, f"{_name(p)} not found, so no timer reads as made"
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        return {}, f"{_name(p)} does not parse ({e}), so no timer reads as made"
    return d, ""


def made_days(p=None):
    """({job: "YYYY-MM-DD"}, problem) from [made] of config/timers.toml, the day each job's Desktop task was made. A file
    that is not there or does not parse gives no day, and a line whose job is not in JOBS or whose day is not a day is
    left out. problem says why in one line, or is "" when all of it reads, so the page reads no timer for what is left
    out and nothing stops."""
    d, problem = _timers(p)
    made = d.get("made", {})
    if problem or not isinstance(made, dict):
        return {}, problem or f"{_name(p or timers_path())}: made is not a table, so no timer reads as made"
    days, bad = {}, []
    for job, day in made.items():
        day = day.isoformat() if isinstance(day, dt.date) and not isinstance(day, dt.datetime) else day
        if job in JOBS and _is_day(day):
            days[job] = day
        else:
            bad.append(str(job))
    return days, (f"{_name(p or timers_path())}: {', '.join(bad)} left out, since each line names a job of "
                  f"scripts/run_job.py and a day as YYYY-MM-DD" if bad else "")


def made_every(p=None):
    """{job: the time its timer was made with} from [every] of config/timers.toml. A time every_problem refuses, or a
    job that is not in JOBS, is left out, so the timer's time reads from its switch."""
    d, _ = _timers(p)
    every = d.get("every", {})
    return {job: t for job, t in (every.items() if isinstance(every, dict) else []) if job in JOBS and not every_problem(t)}


def _load_timers():
    """Read the made days and the press timer's time into JOBS, at load. made is the day of [made]. The press timer's
    every is the time its switch asks for (wanted_every), and its when is the time it runs on: once it is made, the time
    of [every] it was made with, else the switch's. So the page never says a time the app's task does not hold, and a
    new time waits until Set it up for me gives the task its new time (retime). Returns (the problem of the made
    days, the problem of the time), each "" when it reads, and nothing raises."""
    days, made_problem = made_days()
    for job, day in days.items():
        JOBS[job]["made"] = day
    want, every_problem_ = wanted_every()
    made_with = made_every().get(PICKUP, "") if JOBS[PICKUP].get("made") else ""
    JOBS[PICKUP]["every"] = want
    JOBS[PICKUP]["when"] = made_with or want
    return made_problem, every_problem_


MADE_PROBLEM, EVERY_PROBLEM = _load_timers()
TIMERS_HEAD = ("# The day each timer was made in the Claude app, one line a job, as YYYY-MM-DD. "
               "Read by: scripts/run_job.py (made_days)\n")
ANY_HEAD = re.compile(r"^\[([A-Za-z0-9_.-]+)\]\s*(#.*)?$")
ANY_KEY = re.compile(r"^\s*([A-Za-z0-9_-]+)\s*=")


def retime(job=PICKUP):
    """The time the switch asks of a made press timer when it is not the time the timer was made with, else "". The
    app holds the task's time, so a new time reaches the timer only when Set it up for me runs again in a chat in the
    Claude app, which changes the task's time when the app's tool can and says so when it cannot."""
    spec = JOBS.get(job) or {}
    want = str(spec.get("every") or "")
    return want if job == PICKUP and spec.get("made") and want and want != spec.get("when") else ""


def _set_line(lines, table, key, value):
    """Give key the text value in [table] of a TOML file's lines, in place: its own line takes the new value, a trailing
    comment kept, or a new line goes after the last line of the table, or a new table at the end. False when the
    key's line does not read."""
    head = next((i for i, x in enumerate(lines) if (m := ANY_HEAD.match(x.strip())) and m.group(1) == table), None)
    entry = f'{key} = "{value}"\n'
    if head is None:
        lines += (["\n"] if lines and lines[-1].strip() else []) + [f"[{table}]\n", entry]
        return True
    end = next((i for i in range(head + 1, len(lines)) if ANY_HEAD.match(lines[i].strip())), len(lines))
    keys = [i for i in range(head + 1, end) if ANY_KEY.match(lines[i])]
    own = next((i for i in keys if ANY_KEY.match(lines[i]).group(1) == key), None)
    if own is None:
        lines.insert((keys[-1] if keys else head) + 1, entry)
        return True
    m = re.match(r'^(\s*[A-Za-z0-9_-]+\s*=\s*)("[^"\n]*"|[^\s#]+)(.*)$', lines[own].rstrip("\n"))
    if not m:
        return False
    lines[own] = f'{m.group(1)}"{value}"{m.group(3)}\n'
    return True


def write_made(job, day, every=""):
    """Write day, YYYY-MM-DD, as the made day of job in [made] of config/timers.toml, and every, when given, as the
    time its timer was made with in [every], and both in JOBS. Only those lines change. The new text is read again
    before it replaces the file, and a change that would touch any other value writes nothing. Returns
    (changed, problem), problem "" when it went well."""
    p = timers_path()
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raw = TIMERS_HEAD + "[made]\n"
    except (OSError, UnicodeDecodeError) as e:
        return False, f"{_name(p)} could not be read ({e}), so nothing was written"
    try:
        before = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as e:
        return False, f"{_name(p)} does not parse ({e}), so nothing was written. Restore it from git"
    want = {"made": {job: day}, **({"every": {job: every}} if every else {})}
    if any(not isinstance(before.get(t, {}), dict) for t in want):
        return False, f"{_name(p)}: {' or '.join(want)} is not a table, so nothing was written. Restore it from git"
    if all(before.get(t, {}).get(job) == v[job] for t, v in want.items()):
        JOBS[job]["made"] = day
        return False, ""
    lines = [x for x in re.split(r"(?<=\n)", raw) if x]
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    for t, v in want.items():
        if not _set_line(lines, t, job, v[job]):
            return False, f"{_name(p)}: the line of {job} in [{t}] could not be read, so nothing was written. Change it by hand"
    text = "".join(lines)
    try:
        after = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return False, f"{_name(p)}: the change would not parse ({e}), so nothing was written"
    expect = {k: dict(v) if isinstance(v, dict) else v for k, v in before.items()}
    for t, v in want.items():
        expect.setdefault(t, {}).update(v)
    if after != expect:
        return False, f"{_name(p)}: the change touched more than the lines of {job}, so nothing was written"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
    JOBS[job]["made"] = day
    if every:
        JOBS[job]["when"] = every
    return True, ""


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


def take_lease(job, holder, hold_s=LEASE_S, timed=None):
    """(True, "") when holder now holds the lease on the job's steps, (False, why) when another
    run holds a live one. The same holder takes it again and its time starts over, for hold_s, unless
    the hold it has ends later: then it keeps that end, so a close's 45 minutes never cut a claim's
    3 hours (found 14 Nov, when the 20:09 press timer run started while a chat still ran two claims).
    A timed run's lease says so with timed, which last_run reads as proof that the press timer's run
    still runs (F1 of T27 session 5): timed is JOB_TIMED on the command unless the caller says it, as
    the Apply steps in their timer form do, and the same holder taking it again keeps it."""
    timed = bool(os.environ.get(TIMED)) if timed is None else bool(timed)
    p = lease_path(job)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(LOGS / job / ".lease.lock", "a", encoding="utf-8") as f:
        portable.lock(f)
        try:
            d = _lease(job)
            if d and d["holder"] != holder:
                return False, lease_line(job, d)
            t = time.time()
            if d and d["holder"] == holder:
                hold_s = max(hold_s, d["t"] + _held_for(d) - t)  # the same holder keeps the later end
            body = {"holder": holder, "t": t, "since": now(), "hold": hold_s}
            if timed or (d and d.get("timed") is True):
                body["timed"] = True
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(body), encoding="utf-8")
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


START_FORM = "%a %b %d %H:%M:%S %Y"  # as ps -o lstart= prints it and as the app's procStart holds it
START_SLACK_S = 1


def _start_instants(text, utc_too):
    """The moments a start time can stand for, in seconds, or None when it does not read. ps prints local time.
    The app's procStart holds UTC (seen 13 Nov: 07:20:52 in the file, 08:20:52 from ps, in Belgium), so with
    utc_too it is read as UTC or as local time. Local time is read in both folds, for the hour a clock goes back."""
    try:
        when = dt.datetime.strptime(" ".join(text.split()), START_FORM)
    except ValueError:
        return None
    out = {when.replace(fold=0).timestamp(), when.replace(fold=1).timestamp()}
    if utc_too:
        out.add(when.replace(tzinfo=dt.timezone.utc).timestamp())
    return out


def _same_process(pid, started):
    """Whether pid is alive and is the process a session file names. A reused pid has another start
    time. The two start times are compared as moments, within START_SLACK_S, since the file's is UTC
    and ps prints local time. A form that does not read is compared word for word. A file with no
    procStart, or a start time ps does not give, is taken at its pid."""
    if not portable.pid_alive(pid):
        return False
    if not isinstance(started, str) or not started.strip():
        return True
    now_started = portable.started(pid)  # None, as on Windows, keeps the pid, so a live session counts as open
    if not now_started:
        return True
    ps_at, file_at = _start_instants(now_started, False), _start_instants(started, True)
    if ps_at is None or file_at is None:
        return " ".join(now_started.split()) == " ".join(started.split())
    return any(abs(a - b) <= START_SLACK_S for a in ps_at for b in file_at)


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


def rides(job):
    """The job whose timer this job rides on, or "" when it needs a timer of its own."""
    return str(JOBS.get(job, {}).get("ride") or "")


def ride_line(job):
    """What task prints for a job that rides on the press timer, in one plain line."""
    host = JOBS[rides(job)]
    return (f"{job} rides on the press timer, {host['task']}, {JOBS[job]['when']}, so it needs no task of its own. "
            f"Its old task, if one was made, runs until a chat in the Claude app pauses it.")


def _day(day=None):
    if day is None:
        return dt.date.today().isoformat()
    return day.isoformat() if isinstance(day, dt.date) else str(day)


def done_today(job, day=None):
    """"HH:MM" of the job's last done run on that day (today by default), from its log, or None. A failed run, a run
    that was cut off before its end and a run that found the job done already are no done run."""
    iso = _day(day)
    try:
        text = (LOGS / job / f"{iso}.log").read_text(encoding="utf-8")
    except OSError:
        return None
    found = re.findall(rf"^== {re.escape(iso)} (\d{{2}}:\d{{2}}):\d{{2}} {re.escape(job)} done$", text, re.M)
    return found[-1] if found else None


def _week_done(job, today=None):
    """(when, how) when this week's run of a weekly riding job is on record, or None. when is "YYYY-MM-DD HH:MM",
    how is "written" or "under way". It is written in its record (logs/diagnose/latest.json), or the press timer's
    Monday read, a due line a<YYYYMMDD>TZ<n>-diag of logs/actions this week, is done ("written") or running and not
    cut off ("under way"). A record or an entry that does not read never stops a run. today, a date, is the day whose
    week is read, today by default, so the timers' missed days and a test can read another week (T27 session 4)."""
    rec = JOBS[job].get("week_record")
    if not rec:
        return None
    today = today or dt.date.today()
    y, w, _ = today.isocalendar()
    try:
        d = json.loads((LOGS / rec).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = None
    made = d.get("made") if isinstance(d, dict) else None
    if isinstance(d, dict) and d.get("week") == f"{y}-W{w:02d}" and isinstance(made, str) \
            and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", made):
        return made, "written"
    return _week_due_line(job, today)


def _week_due_line(job, today=None):
    """(when, how) of the Monday read due line in logs/actions of the week of today (today by default), done or
    running and not cut, or None."""
    due = JOBS[job].get("due")
    if not due:
        return None
    import map_work  # map_work imports this module, so it is read here
    import run_action
    today = today or dt.date.today()
    for e in reversed(run_action.due_attempts(due, today - dt.timedelta(days=today.weekday()), today)):
        when = str(e.get("started") or "")[:16]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", when):
            continue
        if e.get("status") == "done":
            return when, "written"
        if e.get("status") == "running" and not map_work.is_cut(e):
            return when, "under way"
    return None


def _already(job):
    """(the log line, the printed line) when a timer run of a riding job finds its work done today, or this week for
    the Monday read, by whichever timer came first, else None. A Monday read the press timer is still running reads
    as skipped, not done. A press never asks this, so it always runs."""
    if not rides(job):
        return None
    if JOBS[job].get("steps"):
        t = done_today(job)
        if t:
            return (f"{ALREADY} done at {_day()} {t}, so this run did nothing",
                    f"{job}: already ran today at {t}, nothing ran")
        return None
    week = _week_done(job)
    if week:
        made, how = week
        day = portable.day(dt.date.fromisoformat(made[:10]))
        if how == "under way":
            return (f"skipped: this week's read is under way since {made}, a due line of the press timer",
                    f"{job}: this week's read is under way since {day} at {made[11:]}, nothing ran")
        return (f"{ALREADY} done at {made}, this week's read, so this run did nothing",
                f"{job}: this week's read is written already, on {day} at {made[11:]}, nothing ran")
    return None


def _daily_argv():
    return [sys.executable, str(Path(__file__).resolve()), DAILY]


def _spawn(argv):
    """Start argv detached: its own session (its own process group on Windows), no input, its output appended to
    today's log of the daily run, and no wait. A command a timed session runs is cut at 2 minutes, and the find takes
    about 90 s, so the gate never holds it."""
    d = LOGS / DAILY
    d.mkdir(parents=True, exist_ok=True)
    out = open(d / f"{_day()}.log", "a", encoding="utf-8")
    try:
        kw = ({"creationflags": getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
              if portable.WINDOWS else {"start_new_session": True})
        return subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                close_fds=True, **kw)
    finally:
        out.close()


def daily_jobs():
    """The riding jobs that are plain Python steps, in their order: sweep, then find."""
    return [j for j, spec in JOBS.items() if rides(j) and spec.get("steps")]


def daily_due():
    """The daily jobs that are on and have no done run today. Empty while Pause all is on."""
    out = []
    for job in daily_jobs():
        try:
            on, _ = switched_on(job)
        except ControlsError:
            return []
        if on and not done_today(job):
            out.append(job)
    return out


def start_daily(gate):
    """Start run_job.py daily detached, from the gate, when Pause all is off, this is the main folder and a daily job
    is due. It logs what it did in the gate's log and never prints, so the gate's one line stays its only line."""
    if control("schedule.enabled", bool) is not True or not main_folder()[0]:
        return
    due = daily_due()
    if not due:
        return
    try:
        p = _spawn(_daily_argv())
    except OSError as e:
        log(gate, f"the daily jobs did not start: {e}")
        return
    pid = p.pid
    with warnings.catch_warnings():  # the gate never waits for it, by design, so Python's note on that is not shown
        warnings.simplefilter("ignore", ResourceWarning)
        del p
    log(gate, f"started the daily jobs ({', '.join(due)}), pid {pid}. Each logs its run in logs/<job>, "
              f"and what the run printed is in logs/{DAILY}")


def _run(job, by_hand=False):
    """(exit code, the one line the run prints, whether that line goes to stderr)."""
    spec = JOBS[job]
    if not by_hand:
        already = _already(job)
        if already:
            log(job, already[0])
            return 0, already[1], False
    log(job, f"\n== {now()} {job} start, pid {os.getpid()}")
    try:
        if job == PICKUP and not by_hand:
            start_daily(job)  # before its own switch and lease checks, so the daily jobs never wait on them
        on, why = (True, "") if by_hand else switched_on(job)
    except ControlsError as e:
        log(job, f"refused: {e}")
        return 1, f"{job}: refused, {e}", True
    if not on:
        log(job, f"off: {why}. Nothing ran.")
        return 0, f"{job}: off ({why}), nothing ran", False
    if main_only(spec):
        ok, why = main_folder()
        if not ok:
            log(job, f"refused: {why}")
            return 1, f"{job}: refused, {why}", True
    lock = take_lock(job)
    if lock is None:
        log(job, "skipped: another run of this job holds its lock")
        return (1 if by_hand else 0), f"{job}: another run is still going, skipped", False
    try:
        if not by_hand and spec.get("steps") and rides(job):
            t = done_today(job)  # another timer may have ended its run between the first look and the lock
            if t:
                log(job, f"{ALREADY} done at {_day()} {t}, so this run did nothing")
                return 0, f"{job}: already ran today at {t}, nothing ran", False
        if spec.get("follow"):
            held = _lease(spec.get("lease", job))
            if held:
                log(job, f"skipped: {lease_line(spec.get('lease', job), held)}")
                return 0, f"{job}: another run is still going, skipped", False
            is_open, why = (False, "") if spec.get("alone") else session_open()
            if is_open:
                log(job, f"skipped: {why}")
                return 0, f"{job}: a session is open in the main folder, left for it. {why}.", False
            log(job, f"== {now()} {job} on, its session follows {spec['follow']}")
            return 0, f"{job}: on. Follow the steps in {spec['follow']}.", False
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
                log(job, f"== {now()} {job} failed")
                return 1, f"{job}: timed out after {spec['timeout']} s, see {rel(log_path(job))}", True
            out = (r.stdout or "") + (r.stderr or "")
            if out.strip():
                log(job, out)
                said = next((" ".join(x.split()) for x in reversed((r.stdout or out).splitlines()) if x.strip()), said)
            log(job, f"exit {r.returncode} after {time.monotonic() - start:.1f} s")
            if r.returncode != 0:
                log(job, f"== {now()} {job} failed")
                return r.returncode, f"{job}: step failed, see {rel(log_path(job))}", True
        log(job, f"== {now()} {job} done")
        return 0, (f"{job}: done. {said}" if said else f"{job}: done, nothing to report."), False
    finally:
        portable.unlock(lock)
        lock.close()


def run(job, by_hand=False):
    """by_hand is a press on the control page: the timer switches do not apply, and a run that cannot
    start exits 1, so the page shows it as failed and never as done. It prints exactly one line."""
    code, line, err = _run(job, by_hand)
    print(line, file=sys.stderr if err else sys.stdout)
    return code


def _git_run(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=60)


def _tracker_state():
    """{"clean", "digest"} of the tracker in this folder before the daily runs, or None when there is no record of
    changes to commit to, or git does not answer."""
    if not portable.has_git(ROOT):
        return None
    try:
        r = _git_run("status", "--porcelain", "--", TRACKER_NAME)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return {"clean": not r.stdout.strip(), "digest": _digest()}


def _digest():
    import hashlib
    try:
        return hashlib.sha256((ROOT / TRACKER_NAME).read_bytes()).hexdigest()
    except OSError:
        return None


def commit_rows(ran, before):
    """Commit the tracker by its path when the runs in ran, [(job, the line it said)], changed it, and it had no
    change of its own before they started. One plain line on what came of it, or "" when there is nothing to say.
    A git failure, such as a merge in progress or an index lock, leaves the rows for the next chat. A commit that
    fails while the tracker is the one of the last commit says another run committed the rows first."""
    if not ran or before is None:
        return ""
    if not before["clean"]:
        return "tracker: it held changes before these runs, so the rows are left for the next chat to commit"
    if _digest() == before["digest"]:
        return ""
    lines = [said.rstrip(".") + "." if said else f"{job}: done, nothing to report." for job, said in ran]
    msg = f"The daily jobs of {portable.day(dt.date.today())}: " + " ".join(lines)
    try:
        r = _git_run("commit", "-q", "-m", msg, "--", TRACKER_NAME)
    except (OSError, subprocess.SubprocessError) as e:
        return f"tracker: the commit failed ({type(e).__name__}), so the rows are left for the next chat"
    if r.returncode != 0:
        if _same_as_head():
            return "tracker: another run already committed these rows, so nothing was left to commit"
        why = next((x.strip() for x in (r.stderr or r.stdout or "").splitlines() if x.strip()), f"exit {r.returncode}")
        return f"tracker: the commit failed ({why}), so the rows are left for the next chat"
    return f"tracker: committed. {msg}"


def _same_as_head():
    """True when the tracker in this folder is the one of the last commit, as when the Pickup steps committed it
    while the daily run worked. A git that does not answer is no proof, so it reads False."""
    try:
        return _git_run("diff", "--quiet", "HEAD", "--", TRACKER_NAME).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _said(job, code, line):
    """The line a done run said, for the commit message, or None when the run did not end done."""
    if code != 0 or not line.startswith(f"{job}: done"):
        return None
    return line.removeprefix(f"{job}: done. ").removeprefix(f"{job}: done, nothing to report.")


def timer_run(job):
    """A timer of a riding job's own, such as his old sweep or find task: one run, then its rows committed."""
    before = _tracker_state()
    code, line, err = _run(job)
    said = _said(job, code, line)
    if said is not None:
        msg = commit_rows([(job, said)], before)
        if msg:
            log(job, msg)
    print(line, file=sys.stderr if err else sys.stdout)
    return code


def daily():
    """Each daily job, sweep then find, once a day by its own log, then the tracker committed. The gate starts it
    detached, so what it prints lands in logs/daily. A failed job does not stop the next one."""
    print(f"\n== {now()} {DAILY} start, pid {os.getpid()}")
    try:
        master = control("schedule.enabled", bool)
    except ControlsError as e:
        print(f"{DAILY}: refused, {e}", file=sys.stderr)
        return 1
    if master is not True:
        print(f"{DAILY}: off (schedule.enabled is false), nothing ran")
        return 0
    ok, why = main_folder()
    if not ok:
        print(f"{DAILY}: refused, {why}", file=sys.stderr)
        return 1
    lock = take_lock(DAILY)
    if lock is None:
        print(f"{DAILY}: another run is still going, skipped")
        return 0
    try:
        before = _tracker_state()
        ran, code = [], 0
        for job in daily_jobs():
            c, line, err = _run(job)
            print(line, file=sys.stderr if err else sys.stdout)
            code = code or c
            said = _said(job, c, line)
            if said is not None:
                ran.append((job, said))
        msg = commit_rows(ran, before)
        if msg:
            print(msg)
            for job, _ in ran:
                log(job, msg)
        return code
    finally:
        portable.unlock(lock)
        lock.close()


def log_model(job, words):
    """Append the model a run names to today's log of the job. It never starts with ==, so last_run reads past it."""
    name = " ".join(" ".join(words).split()).lstrip("= ")[:80]
    if not name:
        return None
    line = f"model: {name}, at {now()}"
    log(job, line)
    return name


def last_model(job):
    """{"model", "at"} from the newest model line in the job's logs, or None when no run logged one."""
    for f in sorted((LOGS / job).glob("????-??-??.log"), reverse=True):
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        found = [m for m in (MODEL_LINE.match(x) for x in text.splitlines()) if m]
        if found:
            return {"model": found[-1].group(1), "at": found[-1].group(2)}
    return None


FAMILY = re.compile(r"\b(haiku|sonnet|opus|fable)\b", re.I)  # the family word of a model's name, in any of its forms


def family(name):
    """The family word of a model's name in small letters: opus for Opus 5.5, Claude Opus 5.5 and Opus 5.5
    (claude-opus-5-5). "" when it names none."""
    m = FAMILY.search(str(name or ""))
    return m.group(1).lower() if m else ""


def other_model(job):
    """The model the job's newest run named when it is of another family than the one its task sentence asks for,
    else "". No model line, or one that names no family, is no proof, so it reads "". A Setup card with model_of
    shows by it (interface 5 of T27 session 5), so the proof comes from the run and not from the chat that made it."""
    seen = last_model(job) or {}
    got, want = family(seen.get("model")), family(JOBS.get(job, {}).get("model"))
    return seen["model"] if got and want and got != want else ""


def task(job):
    """The sentence that makes the job's local Desktop scheduled task. A job that rides on the press timer keeps
    the sentence its old task was made from, at that task's own time, as the record of it. The press timer's asks
    for the time of its switch schedule.pickup.every (interface 3 of T27 session 5). task pickup refuses while that
    time does not read, and the sentence says so where a card shows it."""
    spec = JOBS[job]
    when = (spec.get("every") or "at a time its switch does not give yet") if job == PICKUP else spec.get("task_when", spec["when"])
    head = (f"Create a local scheduled task named {spec['task']} that runs only on this computer, "
            f"{when}, in the folder {ROOT}, not in a worktree, in auto mode with the "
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


def _outcome(lines):
    """The lines of a log that say what came of a run: a model line says nothing of it, so it is left out."""
    return [x for x in lines if not MODEL_LINE.match(x)]


# The record a job's Claude session leaves when its run ends, under logs/, {day} the day of the run: a JSON file whose made or
# at is on that day. scripts/diagnose.py write leaves the weekly read's and scripts/replies.py the mail read's. The press
# timer's timed session leaves its own through scripts/run_action.py as its steps end (mark_end). Apply what you saved
# keeps no log of its own, and its row reads the press timer's runs.
SESSION_RECORD = {"diagnose": "diagnose/{day}.json", "replies": "replies/last.json", "pickup": "pickup/end.json"}


def _session_end(job, day, since):
    """"HH:MM" of the end the job's session left on record for its run of day (YYYY-MM-DD) that handed off at since
    ("HH:MM"), or None. A record of an earlier run that day is no end of this one."""
    try:
        d = json.loads((LOGS / SESSION_RECORD[job].format(day=day)).read_text(encoding="utf-8"))
    except (KeyError, OSError, ValueError):
        return None
    when = next((d[k] for k in ("made", "at") if isinstance(d, dict) and isinstance(d.get(k), str)), "")
    m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})", when)
    return m.group(2) if m and m.group(1) == day and m.group(2) >= since else None


def mark_end(job):
    """Leave on record that a run of job ended now, {"at": "YYYY-MM-DD HH:MM:SS"} in its SESSION_RECORD file, which
    last_run reads. scripts/run_action.py calls it for the press timer as a timed session ends its steps, and at
    ending F, before the page is built, so the page it publishes reads the run as done (F2 of T27 session 5)."""
    p = LOGS / SESSION_RECORD[job].format(day=dt.date.today().isoformat())
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": now()}), encoding="utf-8")
    os.replace(tmp, p)


def _running(lease, day, since):
    """True when a timed run holds the lease now, taken on day (YYYY-MM-DD) at or after since ("HH:MM"): the proof that
    the run which handed off at since still runs (F1 of T27 session 5). A chat's lease is no run of the timer, and a
    run that died lets its lease run out."""
    d = _lease(lease) if lease else None
    if not d or d.get("timed") is not True:
        return False
    m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})", str(d.get("since") or ""))
    return bool(m) and m.group(1) == day and m.group(2) >= since


# The publish a timed run owes: the Apply steps in their timer form (scripts/control_page.py) leave their build and
# publish to the end of the Pickup steps, so a run publishes once, after its end is on record (F2 of T27 session 5).
# They leave this mark, and check F --timer then goes on to the build even when no press waits. A timed finish F
# takes it away. A run that died before its publish leaves it, so the next timed run publishes.
OWED = "pickup/publish.json"


def owe_publish():
    p = LOGS / OWED
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": now()}), encoding="utf-8")
    os.replace(tmp, p)


def publish_owed():
    """The time a publish was owed at, or "" when none is. A mark that does not read still says one is owed."""
    p = LOGS / OWED
    if not p.exists():
        return ""
    try:
        at = json.loads(p.read_text(encoding="utf-8")).get("at")
    except (OSError, ValueError, AttributeError):
        at = None
    return at if isinstance(at, str) and at else "a publish is owed, its record does not read"


def publish_paid():
    """Take the mark away once the page is published. True when there was one."""
    p = LOGS / OWED
    if not p.exists():
        return False
    p.unlink(missing_ok=True)
    return True


def last_run(job):
    """The job's last run as he reads it: "30 Oct 08:54, done", from the log's marked lines. A timer run that found
    the job done already reads as that done run. A run whose log ends on its on line handed off to its Claude
    session, which writes no end in the log: it reads done at the time of the session's record of that day
    (SESSION_RECORD), running while a timed run holds the lease its job names (_running), else started, with no
    end on record, and never the bare word on."""
    logs = sorted((LOGS / job).glob("????-??-??.log"))
    if not logs:
        return "Never ran"
    text = _outcome([s.strip() for s in logs[-1].read_text(encoding="utf-8").splitlines() if s.strip()])
    day = portable.day(dt.date.fromisoformat(logs[-1].stem))
    last = text[-1] if text else ""
    m = re.match(rf"{ALREADY} done at (\d{{4}}-\d{{2}}-\d{{2}}) (\d{{2}}:\d{{2}})", last)
    if m:
        return f"{portable.day(dt.date.fromisoformat(m.group(1)))} {m.group(2)}, done"
    if last.startswith("off:"):
        return f"{day}, off, nothing ran"
    if last.startswith("skipped:"):
        return f"{day}, skipped"
    if last.startswith("refused:"):
        return f"{day}, refused"
    for line in reversed(text):
        m = re.match(rf"== \d{{4}}-\d{{2}}-\d{{2}} (\d{{2}}:\d{{2}}):\d{{2}} {re.escape(job)} (\w+)", line)
        if m and m.group(2) == "on":
            end = _session_end(job, logs[-1].stem, m.group(1))
            if end:
                return f"{day} {end}, done"
            if _running(JOBS.get(job, {}).get("lease"), logs[-1].stem, m.group(1)):
                return f"{day} {m.group(1)}, running"
            return f"{day} {m.group(1)}, started, with no end on record"
        if m:
            return f"{day} {m.group(1)}, {m.group(2)}"
    return f"{day}, no end written"


def last_line(job):
    logs = sorted((LOGS / job).glob("????-??-??.log"))
    if not logs:
        return "never ran"
    text = _outcome([s for s in logs[-1].read_text(encoding="utf-8").splitlines() if s.strip()])
    return f"{logs[-1].stem}: {text[-1]}" if text else f"{logs[-1].stem}: empty"


def timer_text(job):
    """Where the job's timer is: its own Desktop task, the press timer's task for a job that rides on it, or none yet."""
    spec = JOBS[job]
    host = JOBS.get(rides(job)) if rides(job) else spec
    if not host or not host.get("made"):
        return NO_TIMER
    return f"Desktop scheduled task {host['task']}" + (f", {spec['when']}" if spec.get("when") else "")


def jobs_state():
    """One dict per job, for list and for the Settings tab of the control page. ride names the timer a job runs inside,
    model is the last model a run of the job logged, {"model", "at"}, or None, and retime the time the press timer's
    switch asks for while its task still holds the time it was made with, else "", so the page can offer Set it up
    for me again."""
    out = []
    for job, spec in JOBS.items():
        on, why = switched_on(job)
        out.append({"job": job, "what": spec["what"], "runs": "yes" if on else f"no, {why}", "timer": timer_text(job),
                    "ride": rides(job), "model": last_model(job),
                    "runs_now": spec.get("runs_now", ""), "last": last_line(job), "last_run": last_run(job),
                    "retime": retime(job)})
    return out


def cmd_list():
    print(f"schedule.enabled = {'true' if control('schedule.enabled', bool) else 'false'}")
    print(f"note: {control('schedule.note', str)}")
    for problem in (MADE_PROBLEM, EVERY_PROBLEM):
        if problem:
            print(f"timers: {problem}")
    for j in jobs_state():
        print(f"\n{j['job']}: {j['what']}")
        print(f"  runs: {j['runs']}")
        print(f"  timer: {j['timer']}")
        if j["model"]:
            print(f"  model: {j['model']['model']}, logged {j['model']['at']}")
        print(f"  last: {j['last']}")
    return 0


def cmd_made(args):
    """made <job> [YYYY-MM-DD]: the day the job's timer was made, today by default, written in config/timers.toml, and
    for the press timer the time it was made with, its switch's time now, so the page says the time the task holds.
    A timer made before keeps its day when no day is named: Set it up for me runs made again once it gave the task a
    new time, and a new time is no new timer, so the missed days and the measures of its runs still count from it."""
    if not 1 <= len(args) <= 2 or args[0] not in JOBS or (len(args) == 2 and not _is_day(args[1])):
        return usage("made takes a job and, when it is not today, the day its timer was made, such as: made pickup 2026-11-04")
    job = args[0]
    if rides(job):
        print(f"{job} rides on the press timer, so it has no timer of its own to record. Nothing was written.", file=sys.stderr)
        return 1
    kept = str(JOBS[job].get("made") or "")
    day = args[1] if len(args) == 2 else kept if _is_day(kept) else dt.date.today().isoformat()
    if day > dt.date.today().isoformat():
        print(f"{job}: {day} is after today, so nothing was written.", file=sys.stderr)
        return 1
    every = str(JOBS[job].get("every") or "") if job == PICKUP else ""
    if job == PICKUP and not every:  # the task was made from a sentence that names this time, so it reads by now
        print(f"{job}: {wanted_every()[1] or 'the time of the press timer does not read'}, so nothing was written.", file=sys.stderr)
        return 1
    changed, problem = write_made(job, day, every)
    if problem:
        print(f"{job}: {problem}", file=sys.stderr)
        return 1
    said = portable.day(dt.date.fromisoformat(day)) + (f", {every}" if every else "")
    print(f"{job}: made on {said}, written in config/timers.toml. Commit that file by path." if changed
          else f"{job}: made on {said} already, nothing changed.")
    return 0


YES_LEAVES = ("replies",)  # the mail read has a yes of its own, asked once Gmail is linked (session 5 of T27, item 5)


def yes_switches(job):
    """The switches a timer's yes turns on, in order. For the press timer: its own, then the switch of each job that rides
    on it, but the mail read, which has a yes of its own once Gmail is linked. For any other job: its own alone. Pause
    all is never one of them, since it is his to set."""
    if job == PICKUP:
        return [f"schedule.{PICKUP}.enabled"] + [f"schedule.{j}.enabled" for j in JOBS if rides(j) == PICKUP and j not in YES_LEAVES]
    return [f"schedule.{job}.enabled"]


def _and(names):
    """Names as he reads them: A, B and C."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def cmd_on(args):
    """on <job>: turn on what yes_switches names, through the code controls.py set runs, each change counted in
    config/map_handled.json, so a flip made on a page built before it is refused there. One line says what is on."""
    if len(args) != 1 or args[0] not in JOBS:
        return usage(f"on takes one job, such as: on pickup. Jobs: {', '.join(JOBS)}")
    import controls
    import map_controls  # each switch by the name the page gives it (LABELS), a job's by its agent's (map_work.JOB_NAMES)
    import map_work
    job, changed = args[0], []
    name = lambda key: map_controls.LABELS.get(key) or map_work.JOB_NAMES.get(key.split(".")[1], key)
    try:
        with controls.record_lock():
            record = controls.load_handled()  # a broken record stops before anything changes
            try:
                for key in yes_switches(job):
                    old, new = controls.set_value(key, "true")
                    if not controls.same(old, new):
                        controls.count_change(record, key, new)
                        changed.append(key)
            finally:
                if changed:
                    controls.save_handled(record)
        paused = control("schedule.enabled", bool) is not True
    except ControlsError as e:
        print(f"{job}: {e}. {'Only ' + _and([name(k) for k in changed]) + ' changed.' if changed else 'Nothing changed.'}",
              file=sys.stderr)
        return 1
    names = [name(k) for k in yes_switches(job)]
    line = f"{_and(names)} {'are' if len(names) > 1 else 'is'} on now."
    if not changed:
        line = f"{_and(names)} {'were' if len(names) > 1 else 'was'} already on, nothing changed."
    if paused:
        line += f" Pause all is on, so {'none runs' if len(names) > 1 else 'it runs only'} once Pause all is off."
    if changed:
        line += " Commit config/controls.toml and config/map_handled.json by path."
    print(f"{job}: {line}")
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
    if argv == [DAILY]:
        return daily()
    if argv[0] == "made":
        return cmd_made(argv[1:])
    if argv[0] == "on":
        return cmd_on(argv[1:])
    if argv[0] == "model":
        if len(argv) < 3 or argv[1] not in JOBS:
            return usage("model takes a job and the model's name, such as: model pickup Sonnet 4.5")
        name = log_model(argv[1], argv[2:])
        if not name:
            return usage("model takes a job and the model's name, such as: model pickup Sonnet 4.5")
        print(f"{argv[1]}: model {name} logged")
        return 0
    if len(argv) == 2 and argv[0] == "task":
        if argv[1] not in JOBS:
            return usage(f"unknown job: {argv[1]}. Jobs: {', '.join(JOBS)}")
        if rides(argv[1]):
            print(ride_line(argv[1]))
            return 1
        ok, why = main_folder() if main_only(JOBS[argv[1]]) else (True, "")
        if not ok:  # a task made from here would run in this folder
            print(f"{argv[1]}: {why}. Run this from the main folder.", file=sys.stderr)
            return 1
        if argv[1] == PICKUP and not JOBS[PICKUP].get("every"):
            print(f"{PICKUP}: no task sentence, since {wanted_every()[1] or 'the time of the press timer does not read'}. "
                  "Nothing was printed to make.", file=sys.stderr)
            return 1
        print(task(argv[1]))
        return 0
    if len(argv) == 1 and argv[0] in JOBS:
        return timer_run(argv[0]) if rides(argv[0]) and JOBS[argv[0]].get("steps") else run(argv[0])
    if len(argv) == 2 and argv[1] == "--now" and argv[0] in JOBS and not JOBS[argv[0]].get("follow"):
        return run(argv[0], by_hand=True)
    return usage(f"unknown job or command: {' '.join(argv)}. Jobs: {', '.join(JOBS)}")


if __name__ == "__main__":
    sys.exit(main())
