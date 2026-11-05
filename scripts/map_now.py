#!/usr/bin/env python3
"""The Home tab of the control page: what waits on him, what waits on Claude, his rulings and the agents.

A library. scripts/control_page.py imports it. build() gives DATA.now and the page's verdict and
tiles, read from config/eyes.toml, tasks/README.md, config/setup.toml, scripts/run_job.py, the
tracker, logs/checks/last.json, logs/replies/last.json and logs/actions/. Only open tasks reach the
page. A ruled card reaches it as its title, its day and the ruling, the rest stays in the file.
agents() is each job of run_job.py, the mail read and the last press, with its last run, whether it is
on and whether it is late. waiting() reads the rulings he saved, for the Apply steps in the docstring
of scripts/control_page.py.

Each card of config/eyes.toml is one call only he makes. On the page he takes its default or writes
his words, saved as changes/ruling.<card id> with choice ("default" or "words"), words, at and
status "waiting". control_page.py splits it into <folder>/rulings/<card id>.json, the body read here.
The page never deletes one. A session applies it in the file the card names as home, then writes
ruling (his words, or the default when he took it), ruled_on and at (the saved at, copied exactly)
on the card. A ruling said in chat is written on its card the same way and keeps the at already on
the card, so the page save it replaces stays applied. A saved ruling waits until its card holds its
at, so a newer save on a ruled card waits again.
"""
import datetime as dt
import os
import re
import time
import tomllib
from pathlib import Path

import controls
import map_controls
import map_work
import portable
import run_job

ROOT = Path(__file__).resolve().parent.parent
EYES = ROOT / "config" / "eyes.toml"
TASKS = ROOT / "tasks" / "README.md"
RULINGS = "rulings"
CARD_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
REQUIRED = ("id", "group", "title", "what", "default", "home", "added")
FIELDS = REQUIRED + ("ask", "question", "choices", "from", "ruling", "ruled_on", "at")
OPEN_STATES = ("open", "built")  # a row with done or "not a task since" never shows
BRIEF = re.compile(r"\bread (tasks/T\d{1,3}_[a-z0-9_]{1,60}\.md)\b")  # the brief a start line names


def eyes_path():
    return Path(os.environ.get("JOB_EYES") or EYES).expanduser().resolve()


def rulings():
    """The [[ruling]] cards of config/eyes.toml, checked, in file order."""
    p = eyes_path()
    try:
        with open(p, "rb") as f:
            items = tomllib.load(f).get("ruling", [])
    except FileNotFoundError:
        raise SystemExit(f"{controls.rel(p)} not found. It holds his rulings, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{controls.rel(p)} does not parse: {e}")
    out, seen = [], set()
    for n, r in enumerate(items, 1):
        where = f"{controls.rel(p)} ruling {n}"
        extra = set(r) - set(FIELDS)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in REQUIRED:
            if not isinstance(r.get(k), str) or not r[k].strip():
                raise SystemExit(f"{where}: {k} is missing")
        for k in ("ask", "question", "from", "ruling", "ruled_on", "at"):
            if k in r and not isinstance(r[k], str):
                raise SystemExit(f"{where}: {k} must be text")
        if "choices" in r and not (isinstance(r["choices"], list) and len(r["choices"]) == 2
                                   and all(isinstance(c, str) and c.strip() for c in r["choices"])):
            raise SystemExit(f"{where}: choices is two short answers, the default first")
        if not CARD_ID.match(r["id"]) or r["id"] in seen:
            raise SystemExit(f"{where}: id {r['id']!r} must be new and use letters, digits and dashes")
        seen.add(r["id"])
        if bool(r.get("ruling", "").strip()) != bool(r.get("ruled_on", "").strip()):
            raise SystemExit(f"{where}: ruling and ruled_on go together")
        if r.get("at") and not r.get("ruled_on"):
            raise SystemExit(f"{where}: at is written only with the ruling")
        out.append({k: r.get(k, "") for k in FIELDS})
    return out


def brief_of(start):
    """The brief a task's start line names, such as tasks/T20_advice.md, when that file is there, or ''."""
    m = BRIEF.search(start or "")
    return m.group(1) if m and (ROOT / m.group(1)).is_file() else ""


def tasks():
    """The rows of the task table in tasks/README.md: id, what, the start line he types, the brief it names, status and
    whether it is done. The page gets the brief, never the start line: its Start press sends the id and the brief, and
    scripts/run_action.py makes the start line from them."""
    out = []
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not re.fullmatch(r"T\d+", cells[0]):
            continue
        status = cells[-1]
        m = re.match(r"(done|built|not a task since)\s+(\d{4}-\d{2}-\d{2})\s*:?\s*(.*)", status, re.S)
        state = "open"
        on, text = "", status
        if m:
            state = {"done": "done", "built": "built"}.get(m.group(1), "closed")
            on, text = m.group(2), m.group(3)
        start = cells[2].replace("`", "")
        out.append({"id": cells[0], "what": cells[1], "start": start, "brief": brief_of(start), "state": state, "on": on,
                    "text": text.replace("`", "")})
    return out


def jobs():
    """run_job's jobs, each with the id of the Setup card that makes its timer."""
    by_job = {c["job"]: c["id"] for c in map_controls.setup_cards() if c["job"]}
    return [dict(j, card=by_job.get(j["job"], "")) for j in run_job.jobs_state()]


def task_press(task, actions):
    """The action a task waits on him to press, when its status says "press <label>", or nothing."""
    text = task["text"].lower()
    return next((a["id"] for a in actions if a["kind"] != "copy" and f"press {a['label'].lower()}" in text), "")


def tracker_now():
    """(parked, sends, positive): rows waiting on his sign-ins by tenant, and the two counts."""
    import tracker
    wb = tracker.load()
    groups, sends, positive = {}, 0, 0
    for sheet in ("Pipeline", "Archive"):
        for d in tracker.rows(wb[sheet]):
            if str(d.get("next_action") or "").strip().upper().startswith("YOURS:"):
                groups.setdefault(tracker.tenant_of(d), []).append(f"{d.get('id')} {tracker.one_line(d.get('company'), 40)}")
            sends += d.get("sent_date") not in (None, "")
            positive += str(d.get("status") or "").strip().upper() in tracker.POSITIVE_REPLIES
    parked = [{"tenant": t, "rows": groups[t]} for t in sorted(groups, key=lambda t: (-len(groups[t]), t.lower()))]
    return parked, sends, positive


def _count(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def checks_now():
    """(passed, total, the last run's time as he reads it), from the last saved run."""
    rows = map_work.last_checks()
    ran = str((rows[0] if rows else {}).get("ran_at") or "")
    try:
        ran = portable.day_time(dt.datetime.strptime(ran, "%Y-%m-%d %H:%M"))
    except ValueError:
        pass
    return sum(r.get("result") == "pass" for r in rows), len(rows), ran


def verdict(waits, ready, passed, total):
    """One plain sentence: what waits on him, what is ready, how the checks stand."""
    parts = [f"{_count(waits, 'thing')} {'waits' if waits == 1 else 'wait'} on you" if waits else "Nothing waits on you",
             f"{_count(ready, 'role')} {'is' if ready == 1 else 'are'} ready to submit" if ready else "no role is ready to submit",
             f"{passed} of {total} checks pass" if total else "no check has run"]
    return f"{parts[0]}, {parts[1]} and {parts[2]}."


def tiles(waits, parked_n, q, sends, positive, passed, total, ran):
    """The six tiles of Now: waits on you, ready to submit, Radar to judge, sent, replies that moved, checks."""
    radar_note = ", ".join(x for x in (f"{q['new_today']} new today" if q["new_today"] else "",
                                       f"{q['radar_held']} wait on your answer" if q["radar_held"] else "") if x)
    return [
        {"n": waits, "label": "Waits on you", "note": f"{_count(parked_n, 'row')} on your sign-ins" if parked_n else "", "tone": "need" if waits else ""},
        {"n": q["ready"], "label": "Ready to submit", "note": f"{q['held']} wait on your answer" if q["held"] else "", "tone": ""},
        {"n": q["radar"], "label": "Radar to judge", "note": radar_note, "tone": ""},
        {"n": sends, "label": "Sent", "note": "", "tone": ""},
        {"n": positive, "label": "Replies that moved", "note": "", "tone": ""},
        {"n": f"{passed} of {total}" if total else "None", "label": "Checks", "note": f"Last run {ran}" if total else "No check has run",
         "tone": "warning" if total and passed < total else ""},
    ]


AGENT_NAMES = {"sweep": "Sweep", "find": "Find on the boards", "apply": "Apply what you saved", "pickup": "Run your presses",
               "diagnose": "Weekly diagnosis", "replies": "Read my mail"}


def _action_for(job, ids):
    """The action that runs a job now, when the closed list has one."""
    return next((a for a in (job, f"{job}-now") if a in ids), "")


def agents(acts=None, timer_rows=None):
    """Each job of run_job.py as an agent, then the mail read and the last press: id, name, what, on, timer,
    when, last, late, line and the action that runs it now, when there is one."""
    import replies
    ids = {a["id"] for a in (map_work.actions() if acts is None else acts) if a["kind"] != "copy"}
    by_job = {t["job"]: t for t in (map_work.timers() if timer_rows is None else timer_rows)}
    try:
        r = replies.last_read()
        mail_last = f"{portable.day(dt.date.fromisoformat(r['day']))}, {_count(r['mails'], 'mail')} read" if r else "Never ran"
    except (OSError, ValueError, KeyError):
        mail_last = "Its record does not read"
    out = []
    for j in run_job.jobs_state():
        t = by_job.get(j["job"], {})
        spec = run_job.JOBS.get(j["job"], {})
        # the mail read is one agent, by press or by its morning timer, and its last read is the mail record's (5 Nov)
        mail = j["job"] == "replies"
        out.append({"id": j["job"], "name": AGENT_NAMES.get(j["job"], j["job"].capitalize()), "what": j["what"],
                    "on": bool(t.get("on")), "timer": bool(t.get("timer")), "when": spec.get("when", "") if t.get("timer") else "",
                    "last": mail_last if mail else j["last_run"], "late": bool(t.get("late")), "line": t.get("line", ""),
                    "action": "replies-read" if mail and "replies-read" in ids else _action_for(j["job"], ids)})
    if not any(o["id"] == "replies" for o in out):  # no mail timer job yet: the mail read is still its own agent
        out.append({"id": "replies", "name": "Read replies", "what": "Reads your mailbox, read only, and logs replies in the tracker",
                    "on": True, "timer": False, "when": "", "last": mail_last, "late": False, "line": "",
                    "action": "replies-read" if "replies-read" in ids else ""})
    rec = map_work.recent()
    if rec:
        e = rec[0]
        label = next((a["label"] for a in (map_work.actions() if acts is None else acts) if a["id"] == e["action"]), e["action"])
        out.append({"id": "presses", "name": "Your presses", "what": f"The last one: {label}", "on": True, "timer": False, "when": "",
                    "last": f"{e.get('finished') or e.get('at') or ''}, {e.get('status') or ''}".strip(", "), "late": False,
                    "line": "", "action": ""})
    return out


def lean(card):
    """A ruled card as the page carries it: what he sees in the fold, the rest stays in config/eyes.toml. Its default
    and choices stay, since Change it shows the default and offers the card's answers before he takes one."""
    return {k: card[k] for k in ("id", "title", "ruling", "ruled_on", "at")} | {k: card[k] for k in ("default", "choices")
                                                                                 if card.get(k)}


def build():
    """(DATA.now, the page's {verdict, tiles})."""
    cards = rulings()
    parked, sends, positive = tracker_now()
    q = map_work.counts()
    setup = [{"id": c["id"], "title": c["title"], "need": c["need"], "gives": c["gives"]} for c in map_controls.setup_cards()]
    when = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    acts = map_work.actions()
    shown = [{k: t[k] for k in ("id", "what", "state", "on", "text", "brief")} | {"press": task_press(t, acts)}
             for t in tasks() if t["state"] in OPEN_STATES]
    timer_rows = map_work.timers()
    now = {"as_of": when, "rulings": [lean(c) if c["ruled_on"] else c for c in cards], "tasks": shown, "setup": setup,
           "jobs": jobs(), "parked": parked, "agents": agents(acts, timer_rows), "late": map_work.late_line(timer_rows)}
    waits = sum(not c["ruled_on"] for c in cards) + len(setup) + sum(bool(t["press"]) for t in shown)
    passed, total, ran = checks_now()
    page = {"verdict": verdict(waits, q["ready"], passed, total),
            "tiles": tiles(waits, sum(len(p["rows"]) for p in parked), q, sends, positive, passed, total, ran)}
    return now, page


def read_saved(folder):
    """[(card id, body)] of the rulings in folder/rulings (or in folder), as control_page.py split them."""
    base = Path(folder)
    d = base / RULINGS if (base / RULINGS).is_dir() else base
    if not d.exists():
        return []  # an empty collection writes no folder
    if not d.is_dir():
        raise SystemExit(f"{folder} is not a folder of saved rulings")
    files = list(d.glob("*.json"))
    if any(time.time() - f.stat().st_mtime > map_controls.STALE_S for f in files):
        raise SystemExit(f"{d} holds files from an earlier read. Read the rulings into a new empty folder.")
    return map_controls._docs(d)


def waiting(folder):
    """[(card or None, body)] for each saved ruling whose card does not hold its at, oldest first."""
    cards = {c["id"]: c for c in rulings()}
    out = []
    for doc_id, body in read_saved(folder):
        if body.get("status") != "waiting":
            continue
        at = map_controls.at_of(body)
        card = cards.get(doc_id)
        if card and card["at"] == at:
            continue
        out.append((card, dict(body, id=doc_id, at=at)))
    return sorted(out, key=lambda x: x[1]["at"])
