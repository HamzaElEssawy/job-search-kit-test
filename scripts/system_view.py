#!/usr/bin/env python3
"""The Insights tab and Settings, The system, of the control page: every part of his system, its skills and agents, the weekly diagnosis,
how many of Claude's own parts are hidden, a run of every check and its activity.

A library. scripts/control_page.py imports it and puts these in the model's system:
  parts()     every part of config/parts.toml: its stage, name, what it does and on or off
  hidden()    how many parts are Claude's own, counted from the same files, so only the number reaches the page
  checks()    a run of each check: the command, pass, fail or waits, seconds and what it found. It runs no job.
              Each runs without JOB_TIMED, so a check a timed pickup runs reads as in a session he opens.
              A line that passes says what it found in plain words, with no file path.
              Five hold what their command printed against the source it reads, read through that source's own
              module, and fail when the two differ. Timers ran on schedule fails when a job that is on has not
              run within its cadence and two hours. Replies from Gmail reports the last read replies.py recorded.
              Whole test suite runs SUITE, the command the merge rule of tasks/README.md names, waits SUITE_WAIT for
              it and says how many tests ran and in how long, as unittest printed it (suite_ran). A suite that fails
              or runs out its wait keeps the id of each test unittest listed as failed under failed on its entry, and
              its line says how many failed of how many ran with the first names that fit (failed_tests, suite_failed).
              Each open task says where it stands reads the block that opens each open task's brief, and fails a
              task with none, one a later commit to its brief or folder left behind, or one whose head still names a
              day from before its lines changed (tasks_stand).
  activity()  one row a day for the last 45 days: commits, sends, Radar rows, sessions, job runs
  tables()    activity and tracker.outcome_tables, what got replies, from one read of the workbook
  skills()    each skill, command, agent and workflow under .claude: what it does, how it starts and the parts that use it
  diagnosis() the last weekly diagnosis, logs/diagnose/latest.json, or None when there is none yet
Nothing here writes the tracker. A job runs as the action of its own part, never as a check.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls  # noqa: E402
import map_work  # noqa: E402
import portable  # noqa: E402
import run_job  # noqa: E402
import usage_facts  # noqa: E402
from control_page import PAGE_URL  # noqa: E402  the control page

CONNECTORS_ON = ["claude.ai Gmail", "claude.ai Google Calendar", "claude.ai Granola", "claude.ai Firecrawl"]
CONNECTORS_HIS = {"claude.ai Gmail", "claude.ai Granola", "claude.ai Firecrawl"}  # they fold under the part they serve
SESSIONS = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT))  # this folder's sessions, none when absent
DAYS = 45


def short(s, n=180):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def parts():
    """Every part of his system, with its stage's name and its state."""
    jobs = run_job.jobs_state()
    names = dict(map_work.STAGES)
    return [{"stage": names[p["stage"]], "name": p["name"], "does": p["does"], "state": map_work.state_of(p, jobs)}
            for p in map_work.parts()]


def hidden():
    """How many of Claude's own parts stay off the page: connectors that are not his system's, plugins and
    skill overrides. Their settings entries stay as they are."""
    off = set()
    try:
        projects = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8")).get("projects", {})
        proj = next((v for k, v in projects.items() if portable.same_path(k, ROOT)), {})
        off = set(proj.get("disabledMcpServers", []))
    except (OSError, ValueError):
        pass
    n = len((set(CONNECTORS_ON) | off) - CONNECTORS_HIS)
    for f in (ROOT / ".claude" / "settings.json", Path.home() / ".claude" / "settings.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        n += len(d.get("enabledPlugins") or {}) + len(d.get("skillOverrides") or {})
    try:
        n += len(json.loads((ROOT / ".claude" / "settings.local.json").read_text(encoding="utf-8")).get("skillOverrides") or {})
    except (OSError, ValueError):
        pass
    return n


class Mismatch(Exception):
    """What a command printed is not what its source holds. The check fails with this line."""


class Waits(Exception):
    """A detail that neither passes nor fails its check: what it checks waits on something, which the line says."""


def differ(what, noun, shown, source, held):
    """The line of a Mismatch: both counts, then the first few that one side has and the other has not."""
    extra = [x for x in shown if x not in held] + [x for x in held if x not in shown]
    return f"{what} prints {len(shown)} {noun}, {source} holds {len(held)}" + (f": {', '.join(extra[:4])}" if extra else "")


def protocol_rules(lines):
    """Every rule row of the Protocol sheet prints under its own name, and every row CLAUDE.md names is there."""
    import tracker
    rows = tracker.rows(tracker.load()["Protocol"])
    if not rows:
        raise Mismatch("The Protocol sheet holds no rule")
    nameless = [d["_row"] for d in rows if not str(d.get("rule") or "").strip()]
    if nameless:
        raise Mismatch(f"Row {nameless[0]} of the Protocol sheet has no rule name, so it prints with no name")
    held = [str(d["rule"]) for d in rows]
    named = re.findall(r"Protocol row ([A-Z][A-Z0-9 ]*[A-Z0-9])", (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))
    gone = [n for n in named if n not in held]
    if gone:
        raise Mismatch(f"The Protocol sheet has no row {gone[0]}, which CLAUDE.md names as a home")
    shown = [m.group(1) for x in lines if (m := re.match(r"^## (.*) \([^()]*\)$", x))]
    if shown != held:
        raise Mismatch(differ("tracker.py protocol", "rules", shown, "the Protocol sheet", held))
    return f"{len(held)} rules print"


def switches_read(lines):
    """The switches controls.py show prints are the keys of config/controls.toml, each says what reads it,
    and none holds a value that cannot run. The last two are the rules of controls.py check."""
    held = [k for k, _ in controls.switches()]
    shown = [m.group(1) for x in lines if (m := re.match(r"^  (\S.*?) = ", x))]
    if shown != held:
        raise Mismatch(differ("controls.py show", "switches", shown, controls.rel(controls.path()), held))
    info = controls.notes()
    homeless = [k for k in held if not info.get(k, ("", ""))[1]]
    if homeless:
        raise Mismatch(f"{homeless[0]}: no comment with '{controls.READ_BY}' above it"
                       + (f". {len(homeless) - 1} more have no home" if len(homeless) > 1 else ""))
    bad = [why for k, v in controls.switches() if (why := controls.bad_value(k, v))]
    if bad:
        raise Mismatch(bad[0] + (f". {len(bad) - 1} more cannot run" if len(bad) > 1 else ""))
    return f"{len(held)} switches, each with a home and a value that can run"


def jobs_listed(lines):
    """Every job run_job.py knows prints with its state, read from its own switch."""
    runs, job = {}, None
    for x in lines:
        if x.partition(": ")[0] in run_job.JOBS:
            job = x.partition(": ")[0]
        elif job and x.startswith("  runs: "):
            runs[job] = x.removeprefix("  runs: ")
    state = {j["job"]: j["runs"] for j in run_job.jobs_state()}
    for j in run_job.JOBS:
        controls.get(f"schedule.{j}.enabled", bool)  # a job without a switch of its own has no state to print
        if runs.get(j) != state[j]:
            raise Mismatch(f"run_job.py list prints {j} as {runs.get(j) or 'nothing'}, its switches say {state[j]}")
    return f"{len(state)} jobs: " + ", ".join(f"{j} {'on' if s == 'yes' else 'off'}" for j, s in state.items())


def radar_open(lines):
    """The open rows find.py radar lists and counts are the open Radar rows of the tracker, as the page reads them."""
    import tracker
    held = sorted(r["id"] for r in map_work.radar_rows(tracker.load())[0])
    count = next((x for x in reversed(lines) if re.match(r"^\d+ open, ", x)), "")
    if not count:
        raise Mismatch("find.py radar prints no count of open rows")
    n = int(count.split()[0])
    shown = sorted(x.split()[0] for x in lines if " | " in x)
    if n != len(held) or shown != held:
        raise Mismatch(differ("find.py radar", "open rows", shown, "the tracker", held) + ("" if n == len(shown) else f". It counts {n}"))
    return count


def parked_rows(lines):
    """The rows tracker.py yours prints, tenant by tenant, are the rows it finds in the workbook, and none is
    already sent or closed, since a parked row ends when he finishes it (08-submit.md)."""
    import tracker
    groups = tracker.yours(tracker.load())
    done = [d for _, ds in groups for d in ds if d.get("status") == "SENT" or d.get("status") in tracker.FINAL_STATUSES]
    if done:
        raise Mismatch(f"Row {done[0].get('id')} is {done[0].get('status')} and still parked as yours to finish"
                       + (f". {len(done) - 1} more" if len(done) > 1 else ""))
    held = [f"{t}: {d.get('id')}" for t, ds in groups for d in ds]
    shown, tenant = [], None
    for x in lines:
        if not x.strip() or x == "nothing marked YOURS:":
            continue
        if not x.startswith(" ") and (m := re.match(r"^(.*) \(\d+\)$", x)):
            tenant = m.group(1)
        else:  # a row, or a line no row should print
            shown.append(f"{tenant}: {x.strip().split(' | ')[0]}" if x.startswith("  ") else f"{tenant}: {tracker.one_line(x, 60)}")
    if shown != held:
        raise Mismatch(differ("tracker.py yours", "rows", shown, "the workbook", held))
    return f"{len(held)} parked row{'' if len(held) == 1 else 's'}" + (": " + ", ".join(f"{t} {len(ds)}" for t, ds in groups) if groups else "")


def timers_on_time(lines):
    """Every job that is on ran on time, read from its own logs by map_work.timers: a job with a timer of its own within
    its cadence and two hours, a job that rides on the press timer by the press timer's runs. A late job fails the
    check. A job that is on with nothing to run it (no timer and no ride, or a ride on a press timer that is off) waits,
    so it never reads as on schedule."""
    rows = map_work.timers()
    late = [r["line"] for r in rows if r["late"]]
    if late:
        raise Mismatch(". ".join(late) + ".")
    waits = [r["line"] for r in rows if r.get("waits")]
    if waits:
        raise Waits(". ".join(waits) + ".")
    on = [r["job"] for r in rows if r["on"] and (r["timer"] or r.get("ride"))]
    return f"{len(on)} timed job{'' if len(on) == 1 else 's'} on, each ran on schedule" if on else "No timed job is on"


def history_built(lines):
    """What history.py built, with no file path: "wrote /dev/null: 717 roles, 40 History rows" reads "717 roles, 40 past CV files"."""
    last = next((x for x in reversed(lines) if x.strip()), "")
    return re.sub(r"\bHistory rows\b", "past CV files", re.sub(r"^wrote .*?: ", "", last))


def count_total(lines):
    row = next((x for x in lines if x.startswith("total")), "")
    parts = row.split()
    return f"{parts[1]} sends, {parts[2]} positive replies, {parts[3]} rejections on record" if len(parts) >= 4 else row


# The whole suite as the merge rule of tasks/README.md runs it before every merge, so the check passes on what a merge
# needs. -t . imports each test as tests.<module>, as a session runs one. A test holds the rule's line to this.
SUITE = ["-m", "unittest", "discover", "-s", "tests", "-t", "."]
# How long the check waits for the suite. It took 813 s on 5 Nov, and 744 s and 1,074 s in two runs on 12 Nov, so the
# old wait of 900 s timed out on a suite that passed (improvement i21). On 14 Nov it took 1,651 s for 2,797 tests, which
# a wait of 30 minutes read as close to its end. 39 minutes leaves that run room to grow by two fifths, and a pass that
# takes most of it says so. It can grow no more here: the press Run checks stops at 44 minutes (config/actions.toml), so
# a suite that runs out its wait still leaves five minutes for the other checks and the saved run, and that stays a
# minute inside the 45 minutes the runner holds its lease for (run_job.LEASE_S). A longer wait needs a longer lease first.
SUITE_WAIT = 39 * 60
WAIT = 900  # every other check, which takes seconds: about 10 s for all of them together on 12 Nov
NEAR = 0.8  # a pass that took more than this share of SUITE_WAIT says its wait needs raising


def _ran(lines):
    """The last "Ran 2412 tests in 1074.3s" line unittest printed, as its match, or None."""
    return next((m for x in reversed(lines) if (m := re.fullmatch(r"Ran (\d+) tests? in (\d+(?:\.\d+)?)s", x.strip()))), None)


def suite_ran(lines):
    """The suite's line from what unittest printed last, on stderr after any test's own output: "Ran 2412 tests in
    1074.3s" then "OK" read "2,412 tests ran in 1,074 s, OK". A pass that took most of SUITE_WAIT says so. A suite
    that printed no count, or found no test, did not run as a merge runs it, so the check fails."""
    ran = _ran(lines)
    if not ran:
        raise Mismatch("The suite printed no count of the tests it ran")
    n, took = int(ran.group(1)), round(float(ran.group(2)))
    if not n:
        raise Mismatch("The suite found no test to run")
    last = next(x.strip() for x in reversed(lines) if x.strip())
    line = f"{n:,} test{'' if n == 1 else 's'} ran in {took:,} s, {last}"
    if took > NEAR * SUITE_WAIT:
        line += f". That is close to the {SUITE_WAIT:,} s this check waits, so its wait needs raising"
    return line


# The head unittest prints for each test it lists as failed, on the line under a rule of = signs: FAIL: or ERROR:, the
# test's name, then its id in brackets. A subtest adds its own brackets after.
FAILED_HEAD = re.compile(r"(FAIL|ERROR): (\S+) \(([^()\s]+)\)")


def failed_tests(lines):
    """The id of each test unittest listed as failed, once each in the order it listed them, from its stderr: the
    FAIL: or ERROR: line under each rule of = signs. A subtest's failure names its test. A module that did not import
    is named by its module, and a class that did not set up by its class and setUpClass. A line a test printed that
    only looks like a head is not under a rule, so it is no name."""
    out, rule = [], False
    for x in lines:
        x = x.rstrip()
        m = FAILED_HEAD.match(x) if rule else None
        rule = len(x) >= 70 and set(x) == {"="}
        if not m:
            continue
        name, where = m.group(2), m.group(3).removeprefix("unittest.loader._FailedTest.")
        tid = where if where == name or where.endswith("." + name) else f"{where}.{name}"
        if tid not in out:
            out.append(tid)
    return out


def _with_names(head, names, n=220, most=3):
    """head, then the first names that fit in n characters, three at most, and how many more. One name too long for
    the line is cut, so the line never runs past n."""
    for i in range(min(most, len(names)), 0, -1):
        more = f" and {len(names) - i} more" if len(names) > i else ""
        line = f"{head}: {', '.join(names[:i])}{more}"
        if len(line) <= n:
            return line
    more = f" and {len(names) - 1} more" if len(names) > 1 else ""
    return f"{head}: {short(names[0], n - len(head) - 2 - len(more))}{more}"


def suite_failed(lines, names):
    """The suite's line when it ran and failed: how many failed of how many ran and in how long, then the first names
    that fit in the line's 220 characters. With no name listed, the count comes from unittest's FAILED line. None
    when it printed no count or ran no test, so the check keeps the last line it printed."""
    ran = _ran(lines)
    if not ran or not int(ran.group(1)):
        return None
    n, took = int(ran.group(1)), round(float(ran.group(2)))
    counts = next((m.group(1) for x in reversed(lines) if (m := re.fullmatch(r"FAILED \((.*)\)", x.strip()))), "")
    k = len(names) or sum(int(v) for key, v in re.findall(r"(failures|errors|unexpected successes)=(\d+)", counts))
    head = f"{k:,} of {n:,} test{'' if n == 1 else 's'} failed in {took:,} s"
    return _with_names(head, names) if names else head


def _text(b):
    """What a process printed, as text: a run that timed out hands it over as bytes, or None for nothing."""
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")


# (name, argv, detail) where detail turns the output lines into the line shown, else the last line is.
# A detail that raises fails the check: Mismatch when the output is not its source, else the source does not read.
CHECKS = [
    ("Tracker rules print", ["scripts/tracker.py", "protocol"], protocol_rules),
    ("Tracker counts", ["scripts/tracker.py", "count"], count_total),
    ("Every switch reads", ["scripts/controls.py", "show"], switches_read),
    ("Jobs and timers list", ["scripts/run_job.py", "list"], jobs_listed),
    ("Radar triage view", ["scripts/find.py", "radar"], radar_open),
    ("Parked rows by tenant", ["scripts/tracker.py", "yours"], parked_rows),
    ("Timers ran on schedule", ["scripts/run_job.py", "list"], timers_on_time),
    ("History page builds (dry)", ["scripts/history.py", "--out", os.devnull], history_built),
    ("Control page builds", ["-c", "import sys;sys.path.insert(0,'scripts');import control_page as c,personal_page as p;"
                             "d=c.build_new();h,f=c.page_new(d);print(len(d['now']['rulings']),'cards,',"
                             "len(p.items_index(d['profile'])),'profile items,',len(h)//1024,'KB,',len(f),'files')"], None),
    ("Whole test suite", SUITE, suite_ran),
]


def check(name, argv, detail=None, timeout=None):
    """One check, in a process of its own from the repo. It waits SUITE_WAIT for the whole suite and WAIT for any
    other, so a check that hangs fails and the next one runs. A detail that raises Waits makes the check wait."""
    timeout = timeout or (SUITE_WAIT if argv == SUITE else WAIT)
    t = time.time()
    waits = False
    suite = detail is suite_ran
    failed = []  # the suite's failing tests by id, kept on its entry so the record names them
    try:
        env = {k: v for k, v in os.environ.items() if k != run_job.TIMED}  # a timed pickup's marker never reaches a check
        r = subprocess.run([sys.executable, *argv], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, env=env)
        out = (r.stdout + "\n" + r.stderr).strip().splitlines()
        tail = next((s for s in reversed(out) if s.strip()), "")
        ok = r.returncode == 0
        if detail and ok:
            try:
                # stdout alone, so a warning never reads as a row. unittest prints its count on stderr, so the suite reads both
                tail = detail(out if detail is suite_ran else r.stdout.strip().splitlines()) or tail
            except Waits as e:
                waits, tail = True, str(e)
            except (Exception, SystemExit) as e:  # controls.ControlsError and tracker's stops are SystemExit
                ok, tail = False, str(e) or type(e).__name__
        if suite and r.returncode != 0:
            failed = failed_tests(r.stderr.splitlines())
            tail = suite_failed(out, failed) or tail
    except subprocess.TimeoutExpired as e:
        ok, tail = False, f"timed out after {timeout} s"
        if suite and (failed := failed_tests(_text(e.stderr).splitlines())):
            tail = _with_names(f"{tail}, with {len(failed)} failed so far", failed)
    return {"check": name, "command": "python3 " + " ".join(a if " " not in a else "'…'" for a in argv),
            "result": "waits" if ok and waits else "pass" if ok else "fail", "seconds": round(time.time() - t, 1),
            "detail": short(tail, 220), **({"failed": failed} if suite else {})}


RIDES = "The mail read rides on the press timer each morning."


def _label(action, fallback):
    """The label of an action of config/actions.toml, so a line names the button he sees."""
    try:
        return next((a["label"] for a in map_work.actions() if a["id"] == action), fallback)
    except SystemExit:
        return fallback


def replies_read():
    """The last read of his mail on record, which replies.py match writes. It passes only on a read within the last
    day and LATE_GRACE_H hours while the mail read is on, since the mail read rides on the press timer each morning
    after 07:00. It waits on an older read, on none, while the mail read is off and while it cannot read the mail
    (map_work.mail_waits). A record that does not read, or one dated after today, fails. A record with no at is its
    day at 00:00 (map_work.last_of)."""
    import replies
    t = time.time()
    try:
        d = replies.last_read()
        on, _ = run_job.switched_on("replies")
        held = map_work.mail_waits()
        if d is not None and dt.date.fromisoformat(d["day"]) > dt.date.today():
            result, detail = "fail", f"The last read is dated {d['day']}, after today"
        elif held:
            result, detail = "waits", f"Read my mail {held}. {RIDES}" if on else f"Read my mail {held}."
        elif d is None:
            result, detail = "waits", ("No read on record yet. " + (RIDES if on else f"The mail read is off, so it reads only when you press {_label('replies-read', 'Read my mail')}."))
        else:
            at = map_work.last_of("replies")
            day = f"{at.day} {at.strftime('%b')}" + (f" at {at:%H:%M}" if d.get("at_kept") else "")
            counts = f"{d['mails']} mail{'' if d['mails'] == 1 else 's'} read, {d['rows']} row{'' if d['rows'] == 1 else 's'} written"
            ago = (dt.date.today() - at.date()).days
            fresh = dt.datetime.now() - at <= dt.timedelta(hours=24 + map_work.LATE_GRACE_H)
            if not on:
                result, detail = "waits", (f"The mail read is off, so it reads only when you press {_label('replies-read', 'Read my mail')}. "
                                           f"Last read on {day}: {counts}.")
            elif fresh:
                result, detail = "pass", f"Last read on {day}: {counts}. {RIDES}"
            else:
                result, detail = "waits", (f"Last read on {day}, {ago} day{'' if ago == 1 else 's'} ago, so the morning read is "
                                           f"late. The next read starts the day before the last read. {RIDES}")
    except (OSError, ValueError, KeyError) as e:
        result, detail = "fail", f"The record of the last mail read does not read: {e}"
    return {"check": "Replies from Gmail", "command": "/replies", "result": result,
            "seconds": round(time.time() - t, 1), "detail": short(detail, 220)}


def _git(root, *args):
    """The lines a git command prints in root, or None when git does not run there or fails, as on a folder with no
    commit yet."""
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.splitlines() if r.returncode == 0 else None


def _block_day(root, brief, at, end, today):
    """The day of the last commit that touched a line of a block, from its head at to its last line end, in the
    author's own time zone, the way git log prints a day. A line no commit holds yet, written since or in a file git
    does not track, counts as today's."""
    lines = _git(root, "blame", "--porcelain", "-L", f"{at},{end}", "--", brief)
    if not lines:
        return today
    heads, sha = {}, ""
    for x in lines:
        first = x.split(" ")[0]
        if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", first):
            sha = first
            heads.setdefault(sha, {})
        elif sha and not x.startswith("\t") and " " in x:
            key, value = x.split(" ", 1)
            heads[sha][key] = value
    days = []
    for sha, f in heads.items():
        try:
            if set(sha) == {"0"}:
                raise ValueError("not committed yet")
            tz = f.get("author-tz", "+0000")
            off = dt.timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5])) * (-1 if tz[0] == "-" else 1)
            days.append(dt.datetime.fromtimestamp(int(f["author-time"]), dt.timezone(off)).date())
        except (KeyError, ValueError, IndexError, OverflowError, OSError):
            days.append(today)
    return max(days, default=today)


# What a line of where it stands keeps off his page (tasks/README.md, the block's form): it speaks to him as you, with
# no code, no file name and no word of Claude's work, in at most STAND_WORDS words. A code is a code mark or an id such
# as E1, T27, e34 or i21. A file is a name with its type, or a path whose first part is a folder of the repo (PATH), so
# yes/no or and/or is no file. A word of Claude's work is one such as merge, worktree, branch, commit or suite. He, his
# or him is how Claude speaks of him, never to him (12 Nov: the review of session 1 of T27). The words and the length
# came from the check before its merge, 13 Nov. 60 words is Claude's line for what reads at once on a phone.
FILE = "names a file"
WORK_WORDS = (("holds a code", re.compile(r"`|\b[A-Z]{1,2}\d{1,3}\b|\b[eir]\d{1,3}\b")),
              (FILE, re.compile(r"\b[\w-]+\.(?:py|md|toml|json|jsonl|js|mjs|css|html|xlsx|txt|sh|pdf)\b")),
              ("uses a word of Claude's work", re.compile(r"\b(?:merg(?:e|es|ed|ing)|worktrees?|branch(?:es)?|commit(?:s|ted)?"
                                                          r"|suite|repo|lease|stash|rebase|diff|pathspec)\b", re.I)),
              ("speaks of you as he", re.compile(r"\b(?:he|his|him|himself)\b", re.I)))
PATH = re.compile(r"(?<![\w./-])([A-Za-z_.-]+)/[A-Za-z_.-]+")
STAND_WORDS = 60


def _working_words(root, brief, at, end):
    """Each line of a block, from its head at to its last line end, that holds a code, names a file, uses a word of
    Claude's work, speaks of him as he or runs over STAND_WORDS words: [(its name, [what])], read from the brief as
    written, since stands drops the code marks. A quoted line that is no new line belongs to the line before it, as
    stands reads it."""
    import map_now
    named = []
    for x in (root / brief).read_text(encoding="utf-8").splitlines()[at:end]:
        body = x.strip()[1:].strip()
        m = map_now.STANDS_LINE.match(body)
        if m:
            named.append([map_now._plain(m.group(1) or ""), body])
        elif body and named:
            named[-1][1] += " " + body
    out = []
    for name, text in named:
        what = [w for w, rx in WORK_WORDS if rx.search(text)
                or (w == FILE and any((root / m.group(1)).is_dir() for m in PATH.finditer(text)))]
        if len(map_now.STANDS_LINE.match(text).group(2).split()) > STAND_WORDS:
            what.append(f"runs over {STAND_WORDS} words")
        if what:
            out.append((name, what if len(what) < 2 else [", ".join(what[:-1]) + " and " + what[-1]]))
    return out


def tasks_stand(today=None):
    """Each open task says where it stands, in the form tasks/README.md gives: the block that opens its brief holds the
    five lines of map_now.STANDS_NAMES, and its day reads and is not after today. Then two things are held against
    the commits. A block is stale when a commit to the brief or the task's folder tasks/<id>/ is dated a later day
    than both the block's day and the last commit to any line of the block: a later session changed the task and
    left the block as it was. Its head is behind when a line of the block changed more than a day after the day the
    head names: the lines are new and the day is old. The day of grace is for a block written late and committed after
    midnight. Without git the block is read and not held against commits, and the line says so. A task is named by
    its plain name, the words of its row before the first colon, never its code. A line that holds a code, names a
    file, uses a word of Claude's work, speaks of him as he or runs over STAND_WORDS words is named too (WORK_WORDS),
    since his page shows it as written. The limit: only
    commits to the brief and its folder count, by their day, so work that lands as code alone never makes a block
    stale. Each session's close writes the block again before its merge, as tasks/README.md says."""
    import map_now
    t = time.time()
    today = today or dt.date.today()
    root = map_now.ROOT
    faults, good, unchecked = [], [], False
    try:
        shown = [x for x in map_now.tasks() if x["state"] in map_now.OPEN_STATES]
        git = portable.has_git(root)
        for x in shown:
            name = " ".join(re.split(r":\s", x["what"], maxsplit=1)[0].replace("`", "").split())[:60] or "A task with no name"
            s = map_now.stands(x["brief"], today) if x["brief"] else {}
            said = {str(n["name"]).lower() for n in s.get("lines", [])}
            missing = [n for n in map_now.STANDS_NAMES if n.lower() not in said]
            if not x["brief"]:
                faults.append(f"{name}: its notes are missing, so where it stands cannot show")
            elif not s:
                faults.append(f"{name}: its notes do not open with where it stands")
            elif missing:
                faults.append(f"{name}: where it stands has no line {', '.join(missing)}")
            elif not s["day"]:
                faults.append(f"{name}: where it stands names no day that reads")
            elif dt.date.fromisoformat(s["day"]) > today:
                faults.append(f"{name}: where it stands is dated {portable.day(dt.date.fromisoformat(s['day']))}, after today")
            else:
                day = dt.date.fromisoformat(s["day"])
                log = _git(root, "log", "--date=short", "--format=%ad", "--", x["brief"], f"tasks/{x['id']}") if git else None
                days = [dt.date.fromisoformat(d) for d in (log or []) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
                unchecked |= log is None
                block = _block_day(root, x["brief"], s["at"], s["end"], today) if log is not None else day
                worded = _working_words(root, x["brief"], s["at"], s["end"])
                if days and max(days) > max(day, block):
                    faults.append(f"{name}: its notes changed on {portable.day(max(days))}, "
                                  f"after where it stands was written on {portable.day(day)}")
                elif block > day + dt.timedelta(days=1):
                    faults.append(f"{name}: where it stands changed on {portable.day(block)} and still says {portable.day(day)}")
                elif not worded:
                    good.append(f"{name}, {portable.day(day)}")
                faults.extend(f"{name}: its line {label} {what[0]}" for label, what in worded)
        if faults:
            result, detail = "fail", ". ".join(faults) + "."
        elif not shown:
            result, detail = "pass", "No open task."
        else:
            result, detail = "pass", (f"{'Each open task says' if len(good) > 1 else 'The open task says'} where it stands: "
                                      f"{'. '.join(good)}.")
        if unchecked:
            detail += " Not checked against the history of changes here."
    except (OSError, ValueError, UnicodeDecodeError) as e:
        result, detail = "fail", f"The task list does not read: {e}"
    return {"check": "Each open task says where it stands", "command": "tasks/README.md", "result": result,
            "seconds": round(time.time() - t, 1), "detail": short(detail, 220)}


def checks():
    rows = [check(n, a, d) for n, a, d in CHECKS]
    rows.append(replies_read())
    rows.append(tasks_stand())
    ran_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    return [dict(r, ran_at=ran_at) for r in rows]


def tables():
    """The two datasets from the tracker, on one read of the workbook. A page build calls this."""
    import tracker
    wb = tracker.load()
    return {"activity": activity(wb), "outcomes": tracker.outcome_tables(wb)}


def activity(wb=None):
    today = dt.date.today()
    days = [(today - dt.timedelta(days=i)).isoformat() for i in range(DAYS - 1, -1, -1)]
    row = {d: {"day": d, "commits": 0, "sends": 0, "radar": 0, "sessions": 0, "job_runs": 0} for d in days}
    log = subprocess.run(["git", "log", f"--since={days[0]}", "--format=%ad", "--date=short"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.split() if portable.has_git(ROOT) else []
    for d in log:
        if d in row:
            row[d]["commits"] += 1
    import tracker
    wb = tracker.load() if wb is None else wb
    for sheet in ("Pipeline", "Archive"):
        for r in tracker.rows(wb[sheet]):
            d = str(r.get("sent_date") or "")[:10]
            if d in row:
                row[d]["sends"] += 1
    for r in tracker.rows(wb["Radar"]):
        d = str(r.get("date_found") or "")[:10]
        if d in row:
            row[d]["radar"] += 1
    if SESSIONS.is_dir():
        for p in SESSIONS.glob("*.jsonl"):
            try:
                with open(p, encoding="utf-8") as f:
                    head = f.readline()
                ts = json.loads(head).get("timestamp", "") if head else ""
            except (OSError, ValueError):
                ts = ""
            d = ts[:10] if ts else dt.date.fromtimestamp(p.stat().st_mtime).isoformat()
            if d in row:
                row[d]["sessions"] += 1
    for job, spec in run_job.JOBS.items():
        if spec.get("follow"):  # its runs are sessions, counted above
            continue
        for p in (run_job.LOGS / job).glob("????-??-??.log"):
            if p.stem in row:
                row[p.stem]["job_runs"] += sum(1 for s in p.read_text(encoding="utf-8").splitlines() if " done" in s)
    return list(row.values())


# ---------- skills and agents ----------

CLAUDE = ROOT / ".claude"


def _front(text):
    """The frontmatter of a markdown file as {key: value}, folded lines joined."""
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out, key = {}, None
    for line in (m.group(1).splitlines() if m else []):
        k = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if k:
            key, v = k.group(1), k.group(2).strip()
            out[key] = "" if v in (">", "|", ">-", "|-") else v.strip("'\"")
        elif key and line.startswith(" "):
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def _first(text, n=200):
    """The first sentence of a text, on one line."""
    t = " ".join(str(text or "").split())
    m = re.match(r"^(.+?[.!?])(\s|$)", t)
    return short(m.group(1) if m else t, n)


def _presses(name, acts, path=""):
    """The labels of the actions whose prompt names this slash command anywhere as a word, or its own file (path, the
    command's file or a typed skill's SKILL.md), or names this agent or workflow."""
    out, slash = [], re.compile(rf"(?<![\w./-])/{re.escape(name)}\b")
    for a in acts:
        text = str(a.get("prompt") or " ".join(a.get("command") or []))
        if slash.search(text) or (path and path in text) or (name == "reviewer" and "reviewer" in text.lower()) \
                or (name == "judge-panel" and "judge panel" in text.lower()):
            out.append(a["label"])
    return out


def skills():
    """[{name, kind, does, starts, parts}] for every skill, command, agent and workflow under .claude. starts says
    how it starts: his presses first, then the timer by the name of its job, then the slash command as one more way to
    say it in a chat (plan B7 of T27). Nothing here when the folder is absent."""
    try:
        acts, found = map_work.actions(), map_work.parts()
    except SystemExit:
        acts, found = [], []
    items = []
    for f in sorted(CLAUDE.glob("skills/*/SKILL.md")):
        fm = _front(f.read_text(encoding="utf-8", errors="replace"))
        name = fm.get("name") or f.parent.name
        typed = fm.get("disable-model-invocation", "").lower() == "true"
        items.append(("skill", name, _first(fm.get("description")), f, [f"/{name}"] if typed else ["Claude uses it when the work needs it"]))
    for f in sorted(CLAUDE.glob("commands/*.md")):
        text = f.read_text(encoding="utf-8", errors="replace")
        head = next((x for x in text.splitlines() if x.startswith("# ")), "")
        does = head.split(" - ", 1)[1].strip() if " - " in head else _first(text)
        items.append(("command", f.stem, does[:1].upper() + does[1:], f, [f"/{f.stem}"]))
    for f in sorted(CLAUDE.glob("agents/*.md")):
        fm = _front(f.read_text(encoding="utf-8", errors="replace"))
        items.append(("agent", fm.get("name") or f.stem, _first(fm.get("description")), f, []))
    for f in sorted(CLAUDE.glob("workflows/*.js")):
        text = f.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"description:\s*'([^']*)'", text)
        items.append(("workflow", f.stem, _first(m.group(1) if m else ""), f, []))
    out = []
    for kind, name, does, f, typed in items:
        rel = controls.rel(f)
        own = rel if kind == "command" or (kind == "skill" and any(x.startswith("/") for x in typed)) else ""
        starts = [f"You press {label}" for label in _presses(name, acts, own)]
        starts += [f"{map_work.JOB_NAMES.get(j, j)}, on {'the press timer' if spec.get('ride') == run_job.PICKUP else 'its own timer'}"
                   for j, spec in run_job.JOBS.items()
                   if name in " ".join(" ".join(map(str, st)) for st in spec.get("steps", [])) or name in str(spec.get("follow", ""))]
        said = [x for x in typed if x.startswith("/")]
        starts += [x for x in typed if not x.startswith("/")]
        starts += [f"{'Or say' if starts else 'Say'} {x} in a chat" for x in said]
        if not starts:
            starts = ["Another part starts it"]
        users = [p["name"] for p in found if name in p.get("skills", []) or rel in p.get("files", [])
                 or any(x.startswith(Path(rel).parent.as_posix() + "/") for x in p.get("files", []) if kind == "skill")]
        out.append({"name": name, "kind": kind, "does": does, "starts": starts, "parts": users})
    return out


def where():
    """{name, lines}: what works where, for the first card of Settings, The system (plan B7 of T27). The Chrome labels
    come from config/actions.toml, making a timer names the button he presses, the make-timer button of
    config/agents.toml (Set it up for me), and the timer line is the fact timer-open of config/usage_facts.toml, To be
    checked once stale, so no line drifts from what runs."""
    try:
        acts = map_work.actions()
    except SystemExit:
        acts = []
    chrome = [a["label"] for a in acts if a.get("chrome")]
    timer = ""
    if any(a["id"] == "make-timer" for a in acts):
        import page_system
        try:
            timer = next((b["label"] for a in page_system.agents_file()["agents"] for b in a["buttons"] if b["action"] == "make-timer"), "")
        except SystemExit:
            pass
    when = {f["id"]: f for f in usage_facts.load()}.get(usage_facts.OPEN)
    needs = []
    if timer:
        needs.append(f"Needs a chat in the Code tab of the Claude app: making a timer, with {timer}. "
                     "Whether a chat there can change or pause a timer is not proven yet.")
    if chrome:
        needs.append("Needs Chrome open: " + " and ".join([", ".join(chrome[:-1]), chrome[-1]] if len(chrome) > 1 else chrome) + ".")
    head = "Any chat you open in your job search folder runs what you press and save"
    lines = [head + (f", except what the next {'line names' if len(needs) == 1 else 'two lines name'}." if needs else ".")]
    lines += needs
    if when:
        lines.append(usage_facts._words(when, None))
    lines.append("A task or an improvement runs in the next chat you open, never on a timer, since it changes the files "
                 "of your system.")
    lines.append("A change to your facts or to a part waits for your yes in a chat.")
    return {"name": "What works where", "lines": lines}


def diagnosis():
    """The last weekly diagnosis, logs/diagnose/latest.json, as the page reads it, or None when there is none or it
    does not read. Each finding keeps id, area, title, evidence, proposal, part and promoted."""
    p = run_job.LOGS / "diagnose" / "latest.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    keep = ("id", "area", "title", "evidence", "proposal", "part")
    found = [{k: short(f.get(k, ""), 600) for k in keep} | {"promoted": f.get("promoted") not in (None, "", False, 0)}
             for f in d.get("findings", []) if isinstance(f, dict) and f.get("id")]
    facts = d.get("facts") if isinstance(d.get("facts"), dict) else {}
    return {"week": short(d.get("week", ""), 20), "made": short(d.get("made", ""), 20),
            "facts": {short(k, 60): v if isinstance(v, (int, float)) else short(v, 120) for k, v in list(facts.items())[:20]},
            "findings": found}
