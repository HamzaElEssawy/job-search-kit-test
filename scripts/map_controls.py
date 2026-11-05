#!/usr/bin/env python3
"""The Settings tab of the control page: its switches, jobs and Setup cards, and the code that applies his switch flips.

A library. scripts/control_page.py imports it. build() is DATA.controls, setup_cards() reads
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
FULL = 1000  # one ArtifactData page; a folder this full may be cut off
IN_MAX = 30  # values in one "in" filter
KEEP = 20  # handled requests kept per switch

LOCKS = {"replies.mode", "replies.send", "replies.draft"}  # mail stays read only, whatever the file says
LOCK_LINE = "this is a lock, mail stays read only"
NOTES = {"schedule.note"}  # text beside the jobs, not a switch
HIDDEN = {"replies.follow_up_days"}  # read only by tracker.py due, which runs when he asks. Follow-ups never show on his page
LABELS = {"build.cv_pages": "CV pages", "schedule.enabled": "All timed jobs", "actions.enabled": "Queued actions run",
          "submit.linkedin_fetch_pause_ms": "LinkedIn fetch pause ms", "values.gambling": "Gambling and betting",
          "values.crypto": "Crypto, digital assets and investment financing", "values.banks_lending_insurance": "Banks, lending and insurance",
          "values.defence": "Defence and weapons", "values.vice": "Tobacco, alcohol and adult content"}
# The names of a closed list (controls.CHOICES) in his words: the page offers only these, and refuses anything else
# before it saves.
CHOICE_LABELS = {"find.channels": {"boards": "Company job boards", "linkedin_saved": "Your LinkedIn saved list",
                                   "lennys": "Lenny's Jobs"}}
# A values switch's four answers, in the words the starter kit's setup asks them.
VALUE_WORDS = {"ask": "Ask me first", "flag": "Go ahead but tell me", "build": "Go ahead", "skip": "Never"}
NEEDS = ("needed", "optional", "later")
CARD_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
CARD_FIELDS = ("id", "title", "gives", "need", "where", "text", "job", "note", "added")


def setup_path():
    return Path(os.environ.get("JOB_SETUP") or SETUP).expanduser().resolve()


def setup_cards():
    """The [[step]] cards of config/setup.toml, checked. A job card's text is the
    sentence run_job.py task prints for that job."""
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
        if ("text" in s) == ("job" in s):
            raise SystemExit(f"{where}: give text or job, one of them")
        if "job" in s:
            if s["job"] not in run_job.JOBS:
                raise SystemExit(f"{where}: job {s['job']!r} is not in scripts/run_job.py")
            text = run_job.task(s["job"])
        else:
            text = s["text"]
        if not isinstance(text, str) or not text.strip():
            raise SystemExit(f"{where}: text is empty")
        cards.append({"id": s["id"], "title": s["title"], "gives": s["gives"], "need": s["need"],
                      "where": s["where"], "text": text.strip("\n"), "note": s.get("note", ""),
                      "job": s.get("job", ""), "added": s["added"]})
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
    """The closed list a switch takes, as [{value, label}] in his words, or None when it takes any value."""
    allowed = controls.choices(key)
    if not allowed:
        return None
    words = CHOICE_LABELS.get(key) or (VALUE_WORDS if key.startswith("values.") else {})
    return [{"value": v, "label": words.get(v) or v.replace("_", " ").capitalize()} for v in allowed]


def refusal_words(key, note):
    """A refusal note as his Settings tab shows it. A name off a closed list reads in his words, with no switch key
    and no internal name of the list."""
    choices = choices_of(key)
    m = re.match(rf"{re.escape(key)} holds only .*, not (.+)$", note) if choices else None
    if not m:
        return note
    names = [c["label"] for c in choices]
    return f"{label_of(key)} takes only {', '.join(names[:-1])} or {names[-1]}, not {m.group(1)}"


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
                         "regex": key in controls.REGEX_LISTS, "limits": controls.LIMITS.get(key), "keep_one": key in controls.NOT_EMPTY})
            if controls.choices(key):
                rows[-1]["choices"] = choices_of(key)  # the page offers these and refuses anything else before it saves
        if rows:  # a section with no switch does not show
            parts.append({"name": part, "note": intros.get(part, ""), "switches": rows})
    return {"as_of": dt.date.today().isoformat(), "note": controls.get("schedule.note", str), "parts": parts,
            "jobs": run_job.jobs_state(), "setup": setup_cards()}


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
