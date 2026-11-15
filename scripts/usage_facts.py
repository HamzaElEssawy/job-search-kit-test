#!/usr/bin/env python3
"""What a press, a timer or a run uses of the owner's Claude plan, from facts with a date only.

config/usage_facts.toml holds every number the page may show about it, each with where it was read and the day it
was checked. A fact checked longer ago than its checked_within_days shows as to be checked. A missing file reads
as no facts, so the lines then say only what each press does by its kind.

USES is the closed list of what a press or a job uses, by what it does, never by a measure. Each action of
config/actions.toml and each job of scripts/run_job.py names one, and scripts/map_work.py and scripts/map_now.py
stop the build on a value outside it. CHATS is what a chat on the page uses, said in the line of each chat.

  load(path)             the facts, those from Anthropic's pages first, then the owner's measures
  stale(fact, today)     true once the fact is older than checked_within_days
  measure_line(today, job)  the measure of a run of the job, by MEASURE_OF, with its day and its caveat. With none,
                         the press timer says no run has been measured and another job says nothing
  timer_line(job, today) the line under a timer: what it uses, and for the press timer its fresh session and measure.
                         When a timer runs is the fact timer-open, said once under The press timer as map_work.KEEP_LINE.
                         The mail read adds its own measure
  once_lines(cap)        the lines said once on Settings: one limit, no allowance, where to look, the weekly limit
                         reached on record and what the cap counts
  idle_runs()            the press timer's runs since it was made, counted from logs/pickup and the ledger
  idle_line()            the runs that found nothing to run, in one line with what would end most of them

python3 scripts/usage_facts.py show prints them all.
"""

import datetime as dt
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portable  # noqa: E402
import run_job  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "config" / "usage_facts.toml"
FACT_FIELDS = ("id", "words", "value", "source", "checked")
FACT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
USES = {
    "none": "No Claude of its own: it runs on your computer.",
    "short": "A short Claude run.",
    "long": "A long Claude run: many steps, files read and written, or Chrome.",
    "heaviest": "The heaviest: other agents check its work.",
}
BY_WHAT = "The line under each press comes from what it does, not from a measure."
# What a chat on the page uses. Its answers come from Claude as the person who views the page, so each counts toward
# that person's limit, the fact one-limit. scripts/page/more.js keeps one copy, CHAT_USES, in each chat's line.
CHATS = "Each answer uses your Claude plan."
TO_CHECK = "To be checked."
NO_MEASURE = "No run has been measured."
RIDES = "It runs inside a run of the press timer."
# The press timer's own words: its run is short when nothing waits, and as long as the press or the long job it carries
CARRIES = ("A short Claude run when nothing waits. A run that carries a press, Read my mail or the weekly read lasts as "
           "long as that work.")
ONCE = ("one-limit", "no-allowance", "usage-where", "weekly-limit")  # said once on Settings, in this order, when held
# the measure shown under each timer that has one, from [measures] of config/usage_facts.toml
MEASURE_OF = {"pickup": "timer-idle", "replies": "timer-mail"}
OPEN = "timer-open"  # the fact of when a timer runs, the home of map_work.KEEP_LINE, said once under The press timer
FRESH = "timer-fresh"  # the fact that each timer run starts a fresh session, which the press timer's uses line adds
IDLE_IMPROVEMENT = "Start an action at once, with no session"  # its title in config/improvements.toml (i07)
RUN_WINDOW_S = 3600  # a press timer run that started a ledger entry within this long ran something
START = re.compile(r"^== (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) pickup start\b")
ON = re.compile(r"^== (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) pickup on\b")


def _rel(p):
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _read(path=None):
    """The facts file as read, or {} when there is none. A file that does not parse stops with one line."""
    p = Path(path) if path else FILE
    try:
        with open(p, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        return {}
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{_rel(p)} does not parse: {e}")


def load(path=None):
    """Every fact, each a dict with its kind: doc for a fact of Anthropic's pages, measure for the owner's own. A
    missing file is no facts. A fact with a field missing, an id seen before or a day that does not read stops."""
    d = _read(path)
    where = _rel(Path(path) if path else FILE)
    items = [("doc", f"fact {n}", f) for n, f in enumerate(d.get("fact", []), 1)]
    items += [("measure", f"measure {k}", dict(f, id=k)) for k, f in (d.get("measures") or {}).items()]
    out, seen = [], set()
    for kind, name, f in items:
        if not isinstance(f, dict):
            raise SystemExit(f"{where} {name}: it must be a table")
        for k in FACT_FIELDS:
            if k == "value":
                if not isinstance(f.get(k), list) or not all(isinstance(x, (int, float)) for x in f[k]):
                    raise SystemExit(f"{where} {name}: value must be a list of numbers")
            elif not isinstance(f.get(k), str) or not f[k].strip():
                raise SystemExit(f"{where} {name}: {k} is missing")
        if kind == "doc" and not str(f.get("url", "")).startswith("https://"):
            raise SystemExit(f"{where} {name}: url must be the page the check read, https://")
        if "caveat" in f and not isinstance(f["caveat"], str):
            raise SystemExit(f"{where} {name}: caveat must be text")
        if not FACT_ID.match(f["id"]) or f["id"] in seen:
            raise SystemExit(f"{where} {name}: id {f['id']!r} must be new and use letters, digits and dashes")
        seen.add(f["id"])
        try:
            dt.date.fromisoformat(f["checked"])
        except ValueError:
            raise SystemExit(f"{where} {name}: checked {f['checked']!r} must be a day, YYYY-MM-DD")
        out.append(dict(f, kind=kind))
    return out


def window():
    """checked_within_days of the file, 30 when it has none."""
    v = _read().get("checked_within_days", 30)
    return v if isinstance(v, int) and v > 0 else 30


def stale(fact, today=None):
    """True once the fact was checked more than checked_within_days before today."""
    today = today or dt.date.today()
    return (today - dt.date.fromisoformat(fact["checked"])).days > window()


def _by_id():
    return {f["id"]: f for f in load()}


def _words(fact, today):
    return fact["words"] + (f" {TO_CHECK}" if stale(fact, today) else "")


def measure_line(today=None, job=None):
    """The measure of a run of the job (the press timer when none is named), by MEASURE_OF, with its day, then its
    caveat, what the figure leaves out, and To be checked once stale. With none, the press timer says that no run has
    been measured, and another job says nothing."""
    today = today or dt.date.today()
    job = job or run_job.PICKUP
    f = next((x for x in load() if x["kind"] == "measure" and x["id"] == MEASURE_OF.get(job)), None)
    if f is None:
        return NO_MEASURE if job == run_job.PICKUP else ""
    day = portable.day(dt.date.fromisoformat(f["checked"]))
    w = f["words"]
    return " ".join(x for x in (f"Measured on {day}, {w[:1].lower() + w[1:]}", f.get("caveat", "").strip(),
                                TO_CHECK if stale(f, today) else "") if x)


def timer_line(job, today=None):
    """The line under a timer: what its job uses. The press timer says CARRIES in place of its short run, since its run
    carries the presses and the long jobs that ride on it, then that each run starts a fresh Claude session, and the
    measure of its run. A job that rides on the press timer and starts Claude says it runs inside its run, then the
    measure of its run when one is held, as the mail read has."""
    today = today or dt.date.today()
    spec = run_job.JOBS.get(job)
    if spec is None:
        raise SystemExit(f"{job}: no such job in scripts/run_job.py")
    words = USES[spec["uses"]]
    if job == run_job.PICKUP:
        fresh = _by_id().get(FRESH)
        return " ".join([CARRIES] + ([_words(fresh, today)] if fresh else []) + [measure_line(today)])
    if spec["uses"] != "none" and spec.get("ride") == run_job.PICKUP:
        return " ".join(x for x in (words, RIDES, measure_line(today, job)) if x)
    return words


def once_lines(cap, today=None):
    """The lines said once on Settings: the facts of ONCE that the file holds, what the daily cap counts, and that
    the line under each press comes from what it does."""
    today = today or dt.date.today()
    facts = _by_id()
    out = [_words(facts[i], today) for i in ONCE if i in facts]
    out.append(f"The daily cap of {cap} counts the Claude runs you press, Read my mail and the weekly read. "
               "A press with no Claude and the timer's own runs never count.")
    return out + [BY_WHAT]


def idle_runs():
    """{"since", "started", "skipped", "off", "refused", "on", "idle"}: the press timer's runs from the day it was
    made, from logs/pickup. A run is on when its session followed the Pickup steps, and idle when it is on and no
    ledger entry started within RUN_WINDOW_S of it, before the next run started."""
    since = run_job.JOBS[run_job.PICKUP].get("made", "")
    out = {"since": since, "started": 0, "skipped": 0, "off": 0, "refused": 0, "on": 0, "idle": 0}
    starts, ons = [], []
    for f in sorted((run_job.LOGS / run_job.PICKUP).glob("????-??-??.log")):
        if f.stem < since:
            continue
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in (x.strip() for x in lines):
            m = START.match(line)
            if m:
                starts.append(m[1])
                continue
            m = ON.match(line)
            if m:
                ons.append(m[1])
            for k in ("skipped", "off", "refused"):
                if line.startswith(f"{k}:"):
                    out[k] += 1
    import map_work  # here, since map_work reads USES from this file
    entries = sorted(str(e.get("started", "")) for e in map_work.ledger() if e.get("started"))
    for t in ons:
        nxt = min([s for s in starts if s > t] or ["9999"])
        end = (dt.datetime.strptime(t, "%Y-%m-%d %H:%M:%S") + dt.timedelta(seconds=RUN_WINDOW_S)).strftime("%Y-%m-%d %H:%M:%S")
        if not any(t <= e < min(nxt, end) for e in entries):
            out["idle"] += 1
    out["started"], out["on"] = len(starts), len(ons)
    return out


def idle_line():
    """One plain line on the press timer's runs that found nothing to run, and what would end most of them. Nothing
    when no run is logged."""
    c = idle_runs()
    if not c["on"]:
        return ""
    since = portable.day(dt.date.fromisoformat(c["since"])) if c["since"] else ""
    return (f"{c['idle']} of the press timer's {c['on']} runs{' since ' + since if since else ''} found nothing to run, "
            "and each still started a Claude session. "
            f"One improvement on Settings, Improvements would end most of them: {IDLE_IMPROVEMENT}. "
            "A press would then start at once, so the timer could run once a day.")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["show"]:
        print(__doc__)
        return 2
    today = dt.date.today()
    for j in run_job.JOBS:
        print(f"{j}: {timer_line(j, today)}")
    import controls
    for line in once_lines(controls.get("actions.daily_cap", int), today) + [idle_line()]:
        if line:
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
