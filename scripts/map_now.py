#!/usr/bin/env python3
"""The Home tab of the control page: what waits on him, what waits on Claude, his rulings and the agents.

A library. scripts/control_page.py imports it. build() gives the model's now, read from config/eyes.toml,
tasks/README.md, config/setup.toml, scripts/run_job.py, the tracker, logs/replies/last.json and
logs/actions/. Only open tasks reach the page, each with where it stands: stands() reads the block that opens
its brief (the form is in tasks/README.md). A ruled card reaches it as its title, its day and the ruling, the
rest stays in the file. So does a card's note: a line a later session adds on a ruled card when a fact the card
states has moved on. It opens with its day and year and never changes what he read or said (note_day()).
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
import usage_facts

ROOT = Path(__file__).resolve().parent.parent
EYES = ROOT / "config" / "eyes.toml"
TASKS = ROOT / "tasks" / "README.md"
RULINGS = "rulings"
CARD_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
REQUIRED = ("id", "group", "title", "what", "default", "home", "added")
FIELDS = REQUIRED + ("ask", "question", "choices", "from", "ruling", "ruled_on", "at", "note", "corrected", "after")
OPEN_STATES = ("open", "built")  # a row with done or "not a task since" never shows
BRIEF = re.compile(r"\bread (tasks/T\d{1,3}_[a-z0-9_]{1,60}\.md)\b")  # the brief a start line names
# Where a task stands: a quoted block that opens its brief, before its first section, as tasks/README.md gives its form.
# Its head names the day, and each line under it is "- Name: text". The five names are the lines every block holds.
STANDS_HEAD = re.compile(r"^>\s*\*\*Where it stands\b,?\s*(.*?)\*\*\s*$")
STANDS_LINE = re.compile(r"^[-*]\s+(?:(.{1,80}?):\s+)?(.*)$")
STANDS_NAMES = ("Done", "Waits on you", "Not proven", "Next", "Approach")
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DAY_SAID = re.compile(r"^(\d{1,2}) ([A-Za-z]{3})[a-z]*\.?(?:,?\s+(\d{4}))?\b")  # 12 Nov, 12 November or 12 Nov 2026
DAY_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\b")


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
        for k in ("ask", "question", "from", "ruling", "ruled_on", "at", "note", "corrected"):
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
        if r.get("note", "").strip():
            if not r.get("ruled_on", "").strip():
                raise SystemExit(f"{where}: a note goes on a ruled card only. Change an open card's what instead")
            if not note_day(r["note"]):
                raise SystemExit(f"{where}: note opens with its day and year, such as 12 Nov 2026")
        if r.get("corrected", "").strip() and (not r.get("note", "").strip() or r["corrected"] not in r["what"]):
            raise SystemExit(f"{where}: corrected names words of what that its note corrects, so it needs the note and the words")
        if "after" in r:  # the card waits for a role at this status or a later one (K4 and piece 6 of T27 session 5)
            import tracker
            if not isinstance(r["after"], str) or r["after"] not in tracker.STATUSES:
                raise SystemExit(f"{where}: after is a status of the tracker in capitals, such as BUILT")
        out.append({k: r.get(k, "") for k in FIELDS})
    return out


def stage_reached():
    """The furthest place in tracker.STATUSES that a role of Pipeline or Archive stands at, or -1 when none does. An open
    card with after reaches the page once that place is at its status or later (build()). The order puts the statuses that
    end a role after BUILT, so a role ended before it was built counts as past it too."""
    import tracker
    wb = tracker.load()
    at = [tracker.STATUSES.index(s) for sheet in ("Pipeline", "Archive") for d in tracker.rows(wb[sheet])
          if (s := str(d.get("status") or "").strip().upper()) in tracker.STATUSES]
    return max(at, default=-1)


def brief_of(start):
    """The brief a task's start line names, such as tasks/T20_advice.md, when that file is there, or ''."""
    m = BRIEF.search(start or "")
    return m.group(1) if m and (ROOT / m.group(1)).is_file() else ""


def day_of(said, today=None):
    """The day a block's head names, as YYYY-MM-DD, or '' when none reads. 12 Nov with no year is the last 12 Nov up
    to today, so a block written in December still reads right in January."""
    today = today or dt.date.today()
    said = str(said or "").strip()
    try:
        m = DAY_ISO.match(said)
        if m:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        m = DAY_SAID.match(said)
        if not m or m.group(2).capitalize() not in MON:
            return ""
        month, day = MON.index(m.group(2).capitalize()) + 1, int(m.group(1))
        if m.group(3):
            return dt.date(int(m.group(3)), month, day).isoformat()
        year = today.year if (month, day) <= (today.month, today.day) else today.year - 1
        return dt.date(year, month, day).isoformat()
    except ValueError:  # a day no month holds, such as 31 Nov
        return ""


def note_day(note):
    """The day a card's note opens with, as YYYY-MM-DD, or '' when it opens with no day and year that read. The year
    is required, since a note is a record and must read the same in any year."""
    said = str(note or "").strip()
    m = DAY_SAID.match(said)
    return day_of(said) if DAY_ISO.match(said) or (m and m.group(3)) else ""


def _plain(text):
    return " ".join(str(text).replace("`", "").replace("**", "").split())


def stands(brief, today=None):
    """Where a task stands, from the block that opens its brief: {day, lines, at, end}, or {} when the brief has none
    before its first section, or cannot be read. day is YYYY-MM-DD ('' when the head names none that reads), lines
    is [{name, text}] in the brief's order, so a line with another name than the five keeps its place, and at and
    end are the line numbers of its head and of its last line. A quoted line that is no new line goes on the line
    before it."""
    if not brief:
        return {}
    try:
        text = (ROOT / brief).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    rows = text.splitlines()
    at = next((n for n, x in enumerate(rows) if x.startswith("## ") or STANDS_HEAD.match(x.strip())), None)
    if at is None or rows[at].startswith("## "):
        return {}
    lines, end = [], at
    for end_at, x in enumerate(rows[at + 1:], start=at + 1):
        x = x.strip()
        if not x.startswith(">"):
            break
        end = end_at
        body = x[1:].strip()
        m = STANDS_LINE.match(body)
        if m:
            lines.append({"name": _plain(m.group(1) or ""), "text": _plain(m.group(2))})
        elif body and lines:
            lines[-1]["text"] = _plain(f"{lines[-1]['text']} {body}")
    return {"day": day_of(STANDS_HEAD.match(rows[at].strip()).group(1), today),
            "lines": [x for x in lines if x["text"]], "at": at + 1, "end": end + 1}


def tasks():
    """The rows of the task table in tasks/README.md: id, what, the start line he types, the brief it names, status,
    whether it is done, and stands, where it stands as the block that opens its brief says ({} when it has none).
    The page gets the brief, never the start line: its Start press sends the id and the brief, and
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
        brief = brief_of(start)
        out.append({"id": cells[0], "what": cells[1], "start": start, "brief": brief, "state": state, "on": on,
                    "text": text.replace("`", ""), "stands": stands(brief)})
    return out


def jobs():
    """run_job's jobs, each with the id of the Setup card that makes its timer and uses, what a run of it uses of the
    Claude plan from the closed list of usage_facts.USES. A job off that list, or one of steps of plain Python that
    names any but none, stops the build with one line."""
    by_job = {c["job"]: c["id"] for c in map_controls.setup_cards() if c["job"]}
    out = []
    for j in run_job.jobs_state():
        spec = run_job.JOBS.get(j["job"], {})
        uses, where = spec.get("uses"), f"scripts/run_job.py job {j['job']}"
        if uses not in usage_facts.USES:
            raise SystemExit(f"{where}: uses is {uses!r}, it must be one of {', '.join(usage_facts.USES)}")
        if (uses == "none") != (bool(spec.get("steps")) and not spec.get("follow")):
            raise SystemExit(f"{where}: uses is {uses}, but steps of plain Python use none and a session uses some")
        out.append(dict(j, card=by_job.get(j["job"], ""), uses=uses))
    return out


def task_press(task, actions):
    """The action a task waits on him to press, when its status says "press <label>", or nothing."""
    text = task["text"].lower()
    return next((a["id"] for a in actions if a["kind"] != "copy" and f"press {a['label'].lower()}" in text), "")


def tracker_now():
    """The rows waiting on his sign-ins, by tenant, the tenant with the most first."""
    import tracker
    wb = tracker.load()
    groups = {}
    for sheet in ("Pipeline", "Archive"):
        for d in tracker.rows(wb[sheet]):
            if str(d.get("next_action") or "").strip().upper().startswith("YOURS:"):
                groups.setdefault(tracker.tenant_of(d), []).append(f"{d.get('id')} {tracker.one_line(d.get('company'), 40)}")
    return [{"tenant": t, "rows": groups[t]} for t in sorted(groups, key=lambda t: (-len(groups[t]), t.lower()))]


def _count(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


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
        out.append({"id": j["job"], "name": map_work.JOB_NAMES.get(j["job"], j["job"].capitalize()), "what": j["what"],
                    "on": bool(t.get("on")), "timer": bool(t.get("timer")), "when": spec.get("when", "") if t.get("timer") else "",
                    "last": mail_last if mail else j["last_run"], "late": bool(t.get("late")), "line": t.get("line", ""),
                    "action": "replies-read" if mail and "replies-read" in ids else _action_for(j["job"], ids)})
    if not any(o["id"] == "replies" for o in out):  # no mail timer job yet: the mail read is still its own agent
        out.append({"id": "replies", "name": map_work.JOB_NAMES["replies"], "what": "Reads your mailbox, read only, and logs replies in the tracker",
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
    and choices stay, since Change it shows the default and offers the card's answers before he takes one. A card with
    a note keeps its what, ask and question beside the note, since the note says what moved on since he read them,
    and corrected, the words of what the note corrects, so the page marks them."""
    keep = ("default", "choices") + (("what", "ask", "question", "note", "corrected") if card.get("note") else ())
    return {k: card[k] for k in ("id", "title", "ruling", "ruled_on", "at")} | {k: card[k] for k in keep if card.get(k)}


def build():
    """The model's now: his ruling cards, the open tasks, the Setup cards, the jobs, the rows parked on his sign-ins,
    the agents and the line on the timers that ran late. An open card with after waits, left out, until a role reaches
    its status: a friend's first page asked about sending before any role was built (K4 of T27 session 5). The tracker
    is read for it only while such a card is open."""
    cards = rulings()
    if any(c["after"] and not c["ruled_on"] for c in cards):
        import tracker
        reached = stage_reached()
        cards = [c for c in cards if c["ruled_on"] or not c["after"] or tracker.STATUSES.index(c["after"]) <= reached]
    parked = tracker_now()
    setup = [{"id": c["id"], "title": c["title"], "need": c["need"], "gives": c["gives"]} for c in map_controls.setup_cards()]
    when = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    acts = map_work.actions()
    shown = [{k: t[k] for k in ("id", "what", "state", "on", "text", "brief", "stands")} | {"press": task_press(t, acts)}
             for t in tasks() if t["state"] in OPEN_STATES]
    timer_rows = map_work.timers()
    return {"as_of": when, "rulings": [lean(c) if c["ruled_on"] else c for c in cards], "tasks": shown, "setup": setup,
            "jobs": jobs(), "parked": parked, "agents": agents(acts, timer_rows), "late": map_work.late_line(timer_rows)}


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
