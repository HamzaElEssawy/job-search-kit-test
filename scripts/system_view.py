#!/usr/bin/env python3
"""The Insights tab and Settings, The system, of the control page: every part of his system, its skills and agents, the weekly diagnosis,
how many of Claude's own parts are hidden, a run of every check and its activity.

A library. scripts/control_page.py imports it and puts these in DATA.system:
  parts()     every part of config/parts.toml: its stage, name, what it does and on or off
  hidden()    how many parts are Claude's own, counted from the same files, so only the number reaches the page
  checks()    a run of each check: the command, pass, fail or waits, seconds and what it found. It runs no job.
              Each runs without JOB_TIMED, so a check a timed pickup runs reads as in a session he opens.
              A line that passes says what it found in plain words, with no file path.
              Five hold what their command printed against the source it reads, read through that source's own
              module, and fail when the two differ. Timers ran on schedule fails when a job that is on has not
              run within its cadence and two hours. Replies from Gmail reports the last read replies.py recorded.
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
    """Every job that is on ran within its cadence and two hours, read from its own logs."""
    rows = map_work.timers()
    late = [r["line"] for r in rows if r["late"]]
    if late:
        raise Mismatch(", ".join(late) + f". A job that is on runs at least every cadence and {map_work.LATE_GRACE_H} hours")
    on = [r["job"] for r in rows if r["on"] and r["timer"]]
    return f"{len(on)} timed job{'' if len(on) == 1 else 's'} on, each ran on schedule" if on else "No timed job is on"


def history_built(lines):
    """What history.py built, with no file path: "wrote /dev/null: 717 roles, 40 History rows" reads "717 roles, 40 past CV files"."""
    last = next((x for x in reversed(lines) if x.strip()), "")
    return re.sub(r"\bHistory rows\b", "past CV files", re.sub(r"^wrote .*?: ", "", last))


def count_total(lines):
    row = next((x for x in lines if x.startswith("total")), "")
    parts = row.split()
    return f"{parts[1]} sends, {parts[2]} positive replies, {parts[3]} rejections on record" if len(parts) >= 4 else row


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
                             "d=c.build();h,f=c.page(d);print(len(d['now']['rulings']),'cards,',"
                             "len(p.items_index(d['profile'])),'profile items,',len(h)//1024,'KB,',len(f),'files')"], None),
    ("Whole test suite", ["-m", "unittest", "discover", "-s", "tests", "-q"],
     lambda lines: " ".join(x for x in lines if x.startswith("Ran ") or x in ("OK",) or x.startswith("FAILED"))),
]


def check(name, argv, detail=None, timeout=900):
    t = time.time()
    try:
        env = {k: v for k, v in os.environ.items() if k != run_job.TIMED}  # a timed pickup's marker never reaches a check
        r = subprocess.run([sys.executable, *argv], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, env=env)
        out = (r.stdout + "\n" + r.stderr).strip().splitlines()
        tail = next((s for s in reversed(out) if s.strip()), "")
        ok = r.returncode == 0
        if detail and ok:
            try:
                tail = detail(r.stdout.strip().splitlines()) or tail  # stdout alone, so a warning never reads as a row
            except (Exception, SystemExit) as e:  # controls.ControlsError and tracker's stops are SystemExit
                ok, tail = False, str(e) or type(e).__name__
    except subprocess.TimeoutExpired:
        ok, tail = False, f"timed out after {timeout} s"
    return {"check": name, "command": "python3 " + " ".join(a if " " not in a else "'…'" for a in argv),
            "result": "pass" if ok else "fail", "seconds": round(time.time() - t, 1), "detail": short(tail, 220)}


def replies_read():
    """The last read of his mail on record, which replies.py match writes. No record waits, one that does not read fails."""
    import replies
    t = time.time()
    try:
        d = replies.last_read()
        days = controls.get("replies.window_days", int)
        if d is None:
            result, detail = "waits", "No read on record. Read replies reads the mail inside a session."
        elif dt.date.fromisoformat(d["day"]) > dt.date.today():
            result, detail = "fail", f"The last read is dated {d['day']}, after today"
        elif (dt.date.today() - dt.date.fromisoformat(d["day"])).days > days:
            ago = (dt.date.today() - dt.date.fromisoformat(d["day"])).days
            result, detail = "waits", (f"Last read on {d['day']}, {ago} days ago. A read looks back {days} days, "
                                       f"so some mail since then is not read. Read replies runs inside a session.")
        else:
            result, detail = "pass", (f"Last read on {d['day']}: {d['mails']} mail{'' if d['mails'] == 1 else 's'} read, "
                                      f"{d['rows']} row{'' if d['rows'] == 1 else 's'} written. Read replies runs inside a session.")
    except (OSError, ValueError) as e:
        result, detail = "fail", f"The record of the last mail read does not read: {e}"
    return {"check": "Replies from Gmail", "command": "/replies", "result": result,
            "seconds": round(time.time() - t, 1), "detail": short(detail, 220)}


def checks():
    rows = [check(n, a, d) for n, a, d in CHECKS]
    rows.append(replies_read())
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


def _presses(name, acts):
    """The labels of the actions whose prompt starts with this slash command or names this agent or workflow."""
    out = []
    for a in acts:
        text = str(a.get("prompt") or " ".join(a.get("command") or []))
        if text.startswith(f"/{name}") or (name == "reviewer" and "reviewer" in text.lower()) \
                or (name == "judge-panel" and "judge panel" in text.lower()):
            out.append(a["label"])
    return out


def skills():
    """[{name, kind, does, starts, parts}] for every skill, command, agent and workflow under .claude. starts says
    how it starts: a line he types, a press on the page or a timer. Nothing here when the folder is absent."""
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
        starts = [f"You type {t}" if t.startswith("/") else t for t in typed]
        starts += [f"You press {label}" for label in _presses(name, acts)]
        starts += [f"A timer, the {j} job" for j, spec in run_job.JOBS.items()
                   if name in " ".join(" ".join(map(str, st)) for st in spec.get("steps", [])) or name in str(spec.get("follow", ""))]
        if not starts:
            starts = ["Another part starts it"]
        users = [p["name"] for p in found if name in p.get("skills", []) or rel in p.get("files", [])
                 or any(x.startswith(Path(rel).parent.as_posix() + "/") for x in p.get("files", []) if kind == "skill")]
        out.append({"name": name, "kind": kind, "does": does, "starts": starts, "parts": users})
    return out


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
