#!/usr/bin/env python3
"""The Settings tab of the control page: its switches, jobs and Setup cards, and the code that applies his switch flips.

A library. scripts/control_page.py imports it. build() is the model's controls, setup_cards() reads
config/setup.toml, and marks_query(), apply() and uncommitted() run the switch part of the Apply
steps in the docstring of scripts/control_page.py.

A flip on the page is saved as changes/switch.<key> with key, value, from, gen, over, at and status
"waiting". control_page.py splits it into <folder>/requests/<key>.json, the body read here. A flip
back to the file's value is saved too, so a session that is already applying the first one still
sees it. The page never marks a flip. A session marks each flip it handled with a new document in
the collection "applied" (applied/<key>@<at>) holding status applied, unchanged or refused, the time
and a note. Marks are never pruned, so they are queried by the flips' at values, never listed.

Each waiting flip without a mark goes through controls.py set, which refuses a key the file does not
have and a value of the wrong type. config/map_handled.json, committed with the switch, counts each
switch's changes and lists the flips sessions handled. The page sends the count it was built with,
so a flip made on a page built before the switch's last change, in chat or by an earlier run, is
refused, and a flip whose mark never landed is never applied again. The marks only create
documents, so they need no version and never touch what he saved.

apply runs from the main folder on branch main, where the switches and the logs live.
"""
import datetime as dt
import json
import os
import re
import subprocess
import time
import tomllib
from pathlib import Path

import controls
import run_job

ROOT = Path(__file__).resolve().parent.parent
SETUP = ROOT / "config" / "setup.toml"
REQUESTS = "requests"
APPLIED = "applied"
STALE_S = 600  # a list and the apply after it take seconds
SAFE_ID = re.compile(r"[^A-Za-z0-9_.~:@+-]")
FULL = 1000  # one ArtifactData page. A folder this full may be cut off
IN_MAX = 30  # values in one "in" filter
KEEP = 20  # handled requests kept per switch

LOCKS = {"replies.mode", "replies.send", "replies.draft"}  # mail stays read only, whatever the file says
LOCK_LINE = "this is a lock, mail stays read only"
NOTES = {"schedule.note"}  # text beside the jobs, not a switch
HIDDEN = {"replies.follow_up_days"}  # read only by tracker.py due, which runs when he asks. Follow-ups never show on his page
# The name he reads for each switch, under Every switch and on a control of Controls that holds that one switch
# (T27 session 4, B3: no name made from a key). A job's switch goes by its agent's name (config/agents.toml), and the
# press timer's by The press timer, since it stops the timer, not the presses, which a chat still runs.
LABELS = {"find.channels": "Where Find roles looks", "find.workday_live": "Workday boards",
          "find.board_location_filter": "Only my places", "find.title_patterns": "Titles kept", "find.title_exclude": "Titles dropped",
          "find.locations": "Places kept", "find.remote_outside": "Places that mean the US only",
          "find.remote_outside_text": "Sentences that mean the US only", "find.posted_within_days": "Posted within, in days",
          "find.cap_per_run": "New roles one find adds", "find.gambling_patterns": "Words that mark gambling",
          "find.crypto_patterns": "Words that mark crypto", "find.high_fit_patterns": "Words that make a role High fit",
          "find.radar_stale_days": "Days a found role is offered",
          "build.cv_pages": "CV pages", "submit.easy_apply_daily_cap": "Easy Apply sends a day",
          "submit.rows_per_session": "Roles one Send in Chrome chat takes", "submit.max_failed_submits": "Failed tries before a role waits on you",
          "submit.linkedin_fetch_pause_ms": "Pause between LinkedIn reads, in ms",
          "replies.mode": "Read only", "replies.send": "Claude sends mail", "replies.draft": "Claude drafts mail",
          "replies.mailbox": "Your application address", "replies.window_days": "Days the first read of your mail looks back",
          "replies.sender_patterns": "Senders of hiring mail", "replies.subject_patterns": "Subjects of hiring mail",
          "replies.cancel_patterns": "Words of a cancel or a move", "replies.invite_patterns": "Words of an invite",
          "replies.rejection_patterns": "Words of a rejection", "replies.receipt_patterns": "Words of a receipt",
          "replies.no_response_days": "Days before No response",
          "actions.enabled": "Your presses run", "actions.daily_cap": "Claude runs a day", "actions.stale_hours": "Hours a press with no role waits",
          "schedule.enabled": "Pause all", "schedule.pickup.enabled": "The press timer",
          "schedule.pickup.every": "How often the press timer runs",
          "values.gambling": "Gambling and betting",
          "values.crypto": "Crypto, digital assets and investment financing", "values.banks_lending_insurance": "Banks, lending and insurance",
          "values.defence": "Defence and weapons", "values.vice": "Tobacco, alcohol and adult content"}
# The switches Controls leaves to Every switch, named so none is missed by chance (T27 session 4, B3): the lists of
# patterns, which are read and changed one by one. Every other switch shows in Controls with its plain name, but the
# note (NOTES) and the hidden switch (HIDDEN). Titles and Places keep their own patterns under their cards.
EVERY_SWITCH_ONLY = {"find.remote_outside_text", "find.gambling_patterns", "find.crypto_patterns", "find.high_fit_patterns",
                     "replies.sender_patterns", "replies.subject_patterns", "replies.cancel_patterns", "replies.invite_patterns",
                     "replies.rejection_patterns", "replies.receipt_patterns"}
# The names of a closed list (controls.CHOICES) in his words: the page offers only these, and refuses anything else
# before it saves. Where Find roles looks offers Company job boards alone, the one name that runs from it. The saved
# list and the boards you sign in to run from their own presses, and the list still takes their names, so a file that
# holds one still reads (newcomer-2 of the check before the merge of T27 session 5).
CHOICE_LABELS = {"find.channels": {"boards": "Company job boards"},
                 "schedule.pickup.every": {"every 3 hours from 08:00 to 22:00": "Every 3 hours, 08:00 to 22:00",
                                           "every 12 hours from 08:00 to 20:00": "Twice a day, 08:00 and 20:00"}}
# A values switch's four answers, in the words the starter kit's setup asks them.
VALUE_WORDS = {"ask": "Ask me first", "flag": "Go ahead but tell me", "build": "Go ahead", "skip": "Never"}
NEEDS = ("needed", "optional", "later")
CARD_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
CARD_FIELDS = ("id", "title", "gives", "need", "where", "text", "job", "switch", "press", "serves", "model_of", "note",
               "added")


def setup_path():
    return Path(os.environ.get("JOB_SETUP") or SETUP).expanduser().resolve()


def setup_cards():
    """The [[step]] cards of config/setup.toml, checked. A job card's text is the
    sentence run_job.py task prints for that job. A switch card names a switch of the Claude app to turn on, never a
    text to paste, so its text is empty. serves names the job whose timer the card helps, and build() shows the card
    only once that timer is made. The check before the merge of T27 session 4 found both. A press card names an action
    of config/actions.toml, which the page draws by its own label, so its text is empty too (piece 5 of T27 session 5:
    the card that links Gmail said to type a line while only a copy button showed). model_of names the job whose
    model the card is about, and build() shows it only once that timer is made and its newest run named a model of
    another family than its task sentence asks for (run_job.other_model, interface 5 of T27 session 5). Such a card
    may hold no text, job, switch or press, since the model is picked in the app's own menu, and then its note says
    how."""
    p = setup_path()
    try:
        with open(p, "rb") as f:
            steps = tomllib.load(f).get("step", [])
    except FileNotFoundError:
        raise SystemExit(f"{controls.rel(p)} not found. It holds the Setup cards, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{controls.rel(p)} does not parse: {e}")
    cards, seen = [], set()
    for n, s in enumerate(steps, 1):
        where = f"{controls.rel(p)} step {n}"
        extra = set(s) - set(CARD_FIELDS)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in ("id", "title", "gives", "need", "where", "added"):
            if not isinstance(s.get(k), str) or not s[k].strip():
                raise SystemExit(f"{where}: {k} is missing")
        if not CARD_ID.match(s["id"]) or s["id"] in seen:
            raise SystemExit(f"{where}: id {s['id']!r} must be new and use letters, digits and dashes")
        seen.add(s["id"])
        if s["need"] not in NEEDS:
            raise SystemExit(f"{where}: need is {s['need']!r}, it must be {', '.join(NEEDS)}")
        given = sum(k in s for k in ("text", "job", "switch", "press"))
        if given != 1 and not ("model_of" in s and given == 0):  # a model card has nothing to copy, its note says the steps
            raise SystemExit(f"{where}: give text, job, switch or press, one of them")
        if given == 0 and not (isinstance(s.get("note"), str) and s["note"].strip()):
            raise SystemExit(f"{where}: note is missing")
        if "press" in s:
            import map_work  # it imports this file, so it is read here, once a card names a press
            if not isinstance(s["press"], str) or s["press"] not in {a["id"] for a in map_work.actions()}:
                raise SystemExit(f"{where}: press {s['press']!r} is not an action of {controls.rel(map_work.ACTIONS_FILE)}")
        for k in ("serves", "model_of"):
            if k in s and s[k] not in run_job.JOBS:
                raise SystemExit(f"{where}: {k} {s[k]!r}, a job that is not in scripts/run_job.py")
        if "switch" in s and (not isinstance(s["switch"], str) or not s["switch"].strip()):
            raise SystemExit(f"{where}: switch is empty")
        if "job" in s:
            if s["job"] not in run_job.JOBS:
                raise SystemExit(f"{where}: job {s['job']!r} is not in scripts/run_job.py")
            text = run_job.task(s["job"])
        else:
            text = s.get("text", "")
        if given and "switch" not in s and "press" not in s and (not isinstance(text, str) or not text.strip()):
            raise SystemExit(f"{where}: text is empty")
        cards.append({"id": s["id"], "title": s["title"], "gives": s["gives"], "need": s["need"],
                      "where": s["where"], "text": text.strip("\n"), "note": s.get("note", ""),
                      "job": s.get("job", ""), "switch": s.get("switch", "").strip(), "press": s.get("press", ""),
                      "serves": s.get("serves", ""), "model_of": s.get("model_of", ""), "added": s["added"]})
    return cards


def shape_of(key, kind):
    """How the page shows a switch: a lock, a note, hidden, a count of patterns that opens on click, or a value."""
    if key in LOCKS:
        return "lock"
    if key in NOTES:
        return "note"
    if key in HIDDEN:
        return "hidden"
    return "patterns" if kind == "list" else "value"


def label_of(key):
    """A switch's plain name: the key's last word in sentence case, or its own."""
    if key in LABELS:
        return LABELS[key]
    m = re.fullmatch(r"schedule\.(\w+)\.enabled", key)
    if m:
        return f"{m.group(1).capitalize()} job on"
    return key.rsplit(".", 1)[-1].replace("_", " ").capitalize()


def choices_of(key):
    """The closed list a switch takes, as [{value, label}] in his words, or None when it takes any value. A list with
    words of its own in CHOICE_LABELS offers only the names those words name."""
    allowed = controls.choices(key)
    if not allowed:
        return None
    words = CHOICE_LABELS.get(key) or (VALUE_WORDS if key.startswith("values.") else {})
    return [{"value": v, "label": words.get(v) or v.replace("_", " ").capitalize()} for v in allowed
            if v in words or key not in CHOICE_LABELS]


# What the page's own check says of a list emptied that keeps one line (badList of scripts/page/s-settings.js), by
# switch. A test holds each sentence equal to the page's.
KEEP_ONE_WORDS = {"replies.cancel_patterns": "This list keeps at least one line, since with none a cancel reads as a rejection.",
                  "find.gambling_patterns": "This list keeps at least one line, since your Gambling and betting value acts on what it marks."}


def refusal_words(key, note):
    """A refusal note in the words of his Settings tab. A name off a closed list reads in his words, with no switch key
    and no internal name of the list. A list emptied that keeps one line, and a line Claude cannot read as words to
    look for, read as the page's own check says them (badList of scripts/page/s-settings.js), the line after it, for a
    flip that got past that check."""
    what, line = controls.refused_for(key, note)
    if what == "keep":
        return KEEP_ONE_WORDS.get(key, "This list keeps at least one line.")
    if what == "pattern":
        return f"Claude cannot read this line as words to look for: {line}"
    if what == "limits":   # the page shows a note in his words, so a number past its limits names the switch as Settings does
        return f"{label_of(key)} takes a number from {line[0]} to {line[1]}{note[note.rindex(', not '):] if ', not ' in note else ''}"
    choices = choices_of(key)
    m = re.match(rf"{re.escape(key)} holds only .*, not (.+)$", note) if choices else None
    if not m:
        return note
    names = [c["label"] for c in choices]
    said = f"{', '.join(names[:-1])} or {names[-1]}" if len(names) > 1 else names[0]
    return f"{label_of(key)} takes only {said}, not {m.group(1)}"


def build():
    info, intros, record = controls.notes(), controls.part_notes(), controls.load_handled()
    parts = []
    for part, node in controls.load().items():
        found = controls.switches(node, part) if isinstance(node, dict) else [(part, node)]
        rows = []
        for key, value in found:
            what, home = info.get(key, ("", ""))
            kind = controls.kind_of(value)
            rows.append({"key": key, "label": label_of(key), "shape": shape_of(key, kind),
                         "value": "" if kind == "list" else controls.fmt(value),  # the page reads a list from raw, and it has a size to stay under
                         "type": kind, "gen": controls.gen_of(record, key),
                         "raw": value if kind != "other" else controls.fmt(value), "what": what, "home": home,
                         "regex": key in controls.REGEX_LISTS, "limits": controls.LIMITS.get(key), "keep_one": key in controls.NOT_EMPTY,
                         "unset": controls.unset(value)})  # a text with no value yet, which the page reads Not set yet
            if controls.choices(key):
                rows[-1]["choices"] = choices_of(key)  # the page offers these and refuses anything else before it saves
        if rows:  # a section with no switch does not show
            parts.append({"name": part, "note": intros.get(part, ""), "switches": rows})
    jobs = run_job.jobs_state()
    made = {j["job"] for j in jobs if str(j.get("timer") or "") not in ("", run_job.NO_TIMER)}
    # a card that serves a timer shows once that timer is made, so a first day with no timer has no chore for it, and a
    # card about a timer's model shows only once a run of it named a model of another family
    return {"as_of": dt.date.today().isoformat(), "note": controls.get("schedule.note", str), "parts": parts,
            "jobs": jobs, "setup": [c for c in setup_cards() if (not c["serves"] or c["serves"] in made)
                                    and (not c["model_of"] or (c["model_of"] in made and run_job.other_model(c["model_of"])))]}


def mark_id(key, at):
    """The id of the mark for one flip: key@at, with any character a document id
    cannot hold as _. The control page builds the same id."""
    return SAFE_ID.sub("_", f"{key}@{at}")[:200]


def _docs(d):
    """[(doc_id, body)] from one collection folder that ArtifactData wrote with out_dir. A saved
    file holds the document body, and its name is the document id."""
    files = sorted(d.glob("*.json")) if d.is_dir() else []
    if len(files) >= FULL:
        raise SystemExit(f"{d} holds {len(files)} documents, so the read may be cut off. Nothing was applied.")
    out = []
    for f in files:
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise SystemExit(f"{f.name} is not JSON: {e}")
        if not isinstance(doc, dict):
            raise SystemExit(f"{f.name} is not a document")
        if isinstance(doc.get("data"), dict) and "id" in doc:  # a whole listing entry
            out.append((str(doc["id"]), doc["data"]))
        else:
            out.append((f.stem, doc))
    return out


def _base(folder):
    base = Path(folder)
    if base.name in (REQUESTS, APPLIED) and not any((base / n).is_dir() for n in (REQUESTS, APPLIED)):
        base = base.parent  # the collection folder itself was given
    if base.exists() and not base.is_dir():
        raise SystemExit(f"{folder} is not a folder of saved requests")
    return base


def read_folder(folder):
    """(requests, marked) from the folder ArtifactData wrote for the collections requests and
    applied. requests is [(doc_id, body)] for the waiting ones, marked the set of mark ids."""
    base = _base(folder)
    if not base.exists():
        return [], set()  # an empty collection writes no folder
    files = list((base / REQUESTS).glob("*.json")) + list((base / APPLIED).glob("*.json"))
    now = time.time()
    if any(now - f.stat().st_mtime > STALE_S for f in files):
        raise SystemExit(f"{base} holds files from an earlier read. Read the requests into a new empty folder.")
    waiting = [(i, b) for i, b in _docs(base / REQUESTS) if b.get("status") == "waiting"]
    return waiting, {i for i, _ in _docs(base / APPLIED)}


def at_of(body):
    """A request's at as text, the form its mark id and the mark's at field use."""
    at = body.get("at")
    return at if isinstance(at, str) else str(at)


def marks_query(folder):
    """The ArtifactData query arguments that read the marks of the waiting requests in folder."""
    requests, _ = read_folder(folder)
    ats = sorted({at_of(b) for _, b in requests})
    return [{"action": "query", "collection": APPLIED,
             "query": {"where": [["at", "in", ats[i:i + IN_MAX]]], "limit": FULL}}
            for i in range(0, len(ats), IN_MAX)]


def as_text(v):
    """A request's value as set reads it. The page sends text, an older or hand-made
    request may hold a JSON value."""
    if isinstance(v, str):
        return v
    if isinstance(v, (bool, int, float, list)):
        return controls.literal(v)
    raise controls.ControlsError(f"the value {v!r} is not text, a number, true or false, or a list")


def check(key, old, want, body, record):
    """Refuse a request made on a page built before the switch's last change. Each change made
    through set is counted (gen), the page sends the count it was built with, and a flip carries
    over, the times of the requests that page saw. The one excuse is a page built just before the
    map applied one of those: a flip made while a session applied the one before it."""
    stale = controls.ControlsError(f"the file changed after you asked, it is now {controls.fmt(old)}. "
                                   f"Flip it again to still get {controls.fmt(want)}")
    behind = controls.ControlsError(f"the page you flipped it on was built before its last change, it is now "
                                    f"{controls.fmt(old)}. Flip it again on the refreshed page to still get {controls.fmt(want)}")
    g, cur = body.get("gen"), controls.gen_of(record, key)
    if not isinstance(g, int) or isinstance(g, bool):
        raise controls.ControlsError("the request has no change count, so it came from an older page. Reload it and flip again")
    if g == cur:
        if "from" in body:
            try:
                was = controls.parse(key, old, as_text(body["from"]))
            except controls.ControlsError:
                raise stale
            if not controls.same(was, old):
                raise stale  # changed by hand, so not counted
        return
    last = (record.get("switches") or {}).get(key) or {}
    over = body.get("over") if isinstance(body.get("over"), list) else []
    if g == cur - 1 and isinstance(last.get("map_at"), str) and last["map_at"] in over:
        try:
            if controls.same(controls.parse(key, old, last.get("value")), old):
                return
        except (controls.ControlsError, TypeError, AttributeError):
            pass
    raise behind


def apply(folder, stamp=None):
    """Apply each waiting request that has no mark yet. Returns (lines, writes, new) where new
    counts the requests handled for the first time.

    A request whose value the file already holds is unchanged. check refuses a request made on a
    page built before the switch's last change, so a newer change made in chat or in an earlier
    run is never overwritten. Every other request goes through set_value. All of it runs under
    the record's lock. Each request is recorded in config/map_handled.json and gets a new mark in
    the collection applied. A request the record already holds was handled before and only gets
    its mark sent again."""
    stamp = stamp or dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    requests, marked = read_folder(folder)
    lines, writes, new = [], [], 0
    with controls.record_lock():
        controls._load.cache_clear()
        record = controls.load_handled()
        handled = record.setdefault("requests", {})
        for doc_id, body in sorted(requests, key=lambda r: at_of(r[1])):
            at, mid = at_of(body), mark_id(doc_id, at_of(body))
            if mid in marked:
                continue
            past = [x for x in handled.get(doc_id, []) if isinstance(x, dict)] if isinstance(handled.get(doc_id), list) else []
            h = next((x for x in past if x.get("at") == at), None)
            if h:
                lines.append(f"{doc_id}: handled {h.get('applied_on', '')}, its mark is sent again")
                writes.append({"op": "set", "collection": APPLIED, "doc_id": mid,
                               "data": {"key": doc_id, "at": at, "status": h.get("status", "refused"),
                                        "applied_on": h.get("applied_on", stamp), "note": h.get("note", "")}})
                continue
            key, value = body.get("key"), body.get("value")
            over = [x for x in body.get("over", []) if isinstance(x, str)][-KEEP:] if isinstance(body.get("over"), list) else []
            try:
                if any(at in (x.get("over") or []) for x in past):
                    raise controls.ControlsError("a newer flip of this switch replaced it")  # read before that one
                if key != doc_id:
                    raise controls.ControlsError(f"the request {doc_id} names the key {key!r}, they must match")
                if key in LOCKS:
                    raise controls.ControlsError(LOCK_LINE)
                old = controls.get(key)
                if isinstance(old, dict):
                    controls.set_value(key, "")  # stops with the part message
                want = controls.parse(key, old, as_text(value))
                if controls.same(old, want):
                    status, note = "unchanged", f"already {controls.fmt(old)}"
                    lines.append(f"{key}: already {controls.fmt(old)}, nothing changed")
                else:
                    check(key, old, want, body, record)
                    old, new_value = controls.set_value(key, as_text(value))
                    controls.count_change(record, key, new_value, map_at=at)
                    status, note = "applied", ""
                    lines.append(f"{key}: was {controls.fmt(old)}, now {controls.fmt(new_value)}")
            except controls.ControlsError as e:
                status, note = "refused", refusal_words(str(key), str(e).replace(str(ROOT) + os.sep, ""))
                lines.append(f"{doc_id}: refused, {note}")
            handled[doc_id] = (past + [{"at": at, "status": status, "note": note, "applied_on": stamp, "over": over}])[-KEEP:]
            controls.save_handled(record)  # right after the change, so a run that dies never applies it twice
            new += 1
            writes.append({"op": "set", "collection": APPLIED, "doc_id": mid,
                           "data": {"key": doc_id, "at": at, "status": status, "applied_on": stamp, "note": note}})
    return lines, writes, new


def uncommitted():
    """The switch files git sees as changed since the last commit, so a run that died before its
    commit is committed by the next one. Files outside the repo, as in tests, are left out."""
    files = [str(p) for p in (controls.path(), controls.handled_path()) if p.is_relative_to(ROOT)]
    if not files or not run_job.portable.has_git(ROOT):
        return []
    r = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *files],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [line[3:] for line in r.stdout.splitlines() if line.strip()]
