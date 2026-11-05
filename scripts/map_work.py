#!/usr/bin/env python3
"""The work data of the control page: the catalogue of his system, the closed list of actions, the open improvements, every application and its detail.

Usage
  python3 scripts/map_work.py record <id> <at> <sha> <note>          log one change to a part as applied, sha "none" when no file changed
  python3 scripts/map_work.py record <id> <at> <sha> <note> --gone   log one whose part left the catalogue

A library as well. scripts/control_page.py imports it. build() is DATA.work, read from config/parts.toml,
config/actions.toml, config/improvements.toml, config/part_changes.toml, config/boards/, the tracker and
logs/actions/. parts(), actions() and improvements() stop with one line on a field that is unknown or wrong.
apps() is the one list of every Pipeline, Archive and open Radar row, small enough to ride in the page, and
details() is the full record of each, written beside the page in chunk files the page fetches when a row opens.
scripts/page_model.py adds the rest of each record to the same files. A record reads its links on the read side
only: a CV in an old batch folder or in ~/Downloads reads as the build's own cv/main_<build_slug>.pdf when there
is one, and a row with no saved posting of its own gets the saved posting file whose top names its link.
timers() says which job that is on has not run on time.

The page never gets a command or a prompt: page_actions() leaves them out, so a press can only name an action.
Radar rows carry only the named fields, so no posting text and no next_action reaches the page. Only his
system is in the catalogue. system_view.hidden() counts what is left out.

His words on a part are saved as changes/part.<part id> with words, at and status "waiting".
control_page.py splits it into <folder>/parts/<part id>.json, the body read by waiting(). A session
applies it only in the files allowed() names, commits it, then runs record, which appends it to
config/part_changes.toml. A saved change waits until that file holds its at. allowed() names only the
commands, the reviewer, the judge panel, the skill files, the board lists and config/improvements.toml. It
never names settings, canon, a script or any other file of config/, so a box cannot rewrite the closed list
of actions, the catalogue or the cards. record refuses a commit that changed any other file, except on the part
WORDS_PART: his Titles and Places boxes save there, and a session applies those lines as switch changes through
controls.py set, so a commit of that part may also change SWITCH_FILES.
"""
import datetime as dt
import json
import re
import sys
import time
import tomllib
from pathlib import Path, PurePosixPath
import posixpath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls  # noqa: E402
import map_controls  # noqa: E402
import portable  # noqa: E402
import run_job  # noqa: E402

PARTS_FILE = ROOT / "config" / "parts.toml"
ACTIONS_FILE = ROOT / "config" / "actions.toml"
IMPROVEMENTS_FILE = ROOT / "config" / "improvements.toml"
PART_CHANGES = ROOT / "config" / "part_changes.toml"
PARTS = "parts"  # the folder control_page.py splits his words on a part into
CANON = ".claude/skills/job-application-assistant/01-candidate-profile.md"
IMPROVEMENTS_REL = "config/improvements.toml"
EDITED_DIRS = (".claude/commands/", ".claude/skills/", "config/boards/")
EDITED_FILES = {IMPROVEMENTS_REL, ".claude/agents/reviewer.md", ".claude/workflows/judge-panel.js"}
SCRIPT = re.compile(r"scripts/[A-Za-z0-9_]+\.py")
SHA = re.compile(r"[0-9a-f]{7,40}")
NO_COMMIT = "none"  # record's sha when his words changed no file
WORDS_PART = "find"  # the part his Titles and Places boxes save on, applied as switch changes
SWITCH_FILES = ("config/controls.toml", "config/map_handled.json")  # the files controls.py set changes
STAGES = [("find", "Find"), ("judge", "Judge"), ("build", "Build"), ("panel", "Panel"), ("review", "Review"),
          ("submit", "Submit"), ("replies", "Replies"), ("interview", "Interview"), ("profile", "Profile"),
          ("system", "System")]
PART_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
IMPROVEMENT_ID = re.compile(r"^i\d{2,3}$")
PART_TEXT = ("id", "name", "stage", "does", "in", "out", "view", "edit")
PART_LISTS = ("switches", "files", "skills", "actions")
PART_OPTIONAL = ("state", "link")
ACTION_FIELDS = {"id", "label", "part", "kind", "needs_claude", "command", "prompt", "line", "args", "rows", "from",
                 "limit_s", "writes_tracker", "refuse_held", "says", "timer_ok", "does", "sits", "chrome"}
ACTION_TEXT = {"run": "command", "claude": "prompt", "copy": "line"}
PAGE_ACTION = ("id", "label", "part", "kind", "needs_claude", "args", "from", "line", "rows", "timer_ok", "does", "sits", "chrome")  # never command or prompt
IMPROVEMENT_FIELDS = ("id", "part", "title", "gains", "test", "source", "added")
RECENT = 20  # ledger entries the page gets, a day's at actions.daily_cap. Older results reach it live from actions_done
RADAR_SHOWN = 60  # open Radar rows Home gets in full, judged first, then best fit and newest. Applications lists every one
FILE_TEXT_MAX = 16000  # characters of one file the page carries, the rest stays in the file, so the page stays under its size
SKILL_DIR = ".claude/skills/job-application-assistant/"
RULE_FILES = tuple(SKILL_DIR + f for f in ("05-cv-templates.md", "06-cover-letter-templates.md", "03-writing-style.md", "09-voice.md"))
# the files Settings, Your rules, shows read only: they ride whole in files.json, which loads only when one opens
CUT_S = 3 * 3600  # a ledger entry still running after this reads as cut off
CUT_OFF = "Cut off, press again."
REVIEWER = re.compile(r"[^.|]*\breviewer\b(?!-)[^.|]*", re.I)  # not "reviewer-cited", which is a source
HEADER = """# Changes he asked for in his own words on a part of the control page, each applied and committed by a session he
# opened. python3 scripts/map_work.py record writes each entry, and a saved change waits until this file holds its at.
# Never edited by hand.
"""


def _read(p, key):
    try:
        with open(p, "rb") as f:
            d = tomllib.load(f)
    except FileNotFoundError:
        raise SystemExit(f"{controls.rel(p)} not found. Restore it from git.")
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{controls.rel(p)} does not parse: {e}")
    return d.get(key, []), d


def parts():
    """The [[part]] rows of config/parts.toml, checked, in file order."""
    items, _ = _read(PARTS_FILE, "part")
    out, seen, stages = [], set(), {s for s, _ in STAGES}
    for n, r in enumerate(items, 1):
        where = f"{controls.rel(PARTS_FILE)} part {n}"
        extra = set(r) - set(PART_TEXT) - set(PART_LISTS) - set(PART_OPTIONAL)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in PART_TEXT:
            if not isinstance(r.get(k), str) or not r[k].strip():
                raise SystemExit(f"{where}: {k} is missing")
        for k in PART_LISTS:
            if not isinstance(r.get(k), list) or not all(isinstance(x, str) for x in r[k]):
                raise SystemExit(f"{where}: {k} must be a list of text")
        if not PART_ID.match(r["id"]) or r["id"] in seen:
            raise SystemExit(f"{where}: id {r['id']!r} must be new and use letters, digits and dashes")
        seen.add(r["id"])
        if r["stage"] not in stages:
            raise SystemExit(f"{where}: stage {r['stage']!r} is not one of the stages")
        if r["edit"] not in ("box", "profile"):
            raise SystemExit(f"{where}: edit is {r['edit']!r}, it must be box or profile")
        for f in r["files"]:
            if not clean_path(f):
                raise SystemExit(f"{where}: the file {f!r} must be a plain path from the repo folder")
        out.append(dict(r))
    return out


def actions():
    """The [[action]] rows of config/actions.toml, checked, in file order."""
    items, _ = _read(ACTIONS_FILE, "action")
    out, seen = [], set()
    for n, a in enumerate(items, 1):
        where = f"{controls.rel(ACTIONS_FILE)} action {n}"
        extra = set(a) - ACTION_FIELDS
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in ("id", "label", "part", "kind", "does", "sits"):  # does and sits draw Settings, Every press
            if not isinstance(a.get(k), str) or not a[k].strip():
                raise SystemExit(f"{where}: {k} is missing")
        if not isinstance(a.get("chrome", False), bool):
            raise SystemExit(f"{where}: chrome must be true or false")
        if not PART_ID.match(a["id"]) or a["id"] in seen:
            raise SystemExit(f"{where}: id {a['id']!r} must be new and use letters, digits and dashes")
        seen.add(a["id"])
        if a["kind"] not in ACTION_TEXT:
            raise SystemExit(f"{where}: kind is {a['kind']!r}, it must be run, claude or copy")
        if a.get("needs_claude") is not (a["kind"] == "claude"):
            raise SystemExit(f"{where}: needs_claude must be true for kind claude only")
        if not isinstance(a.get("timer_ok"), bool) or (a["timer_ok"] and a["kind"] == "copy"):
            raise SystemExit(f"{where}: timer_ok must be true or false, and false for a copy line")
        given = [k for k in ACTION_TEXT.values() if k in a]
        if given != [ACTION_TEXT[a["kind"]]]:
            raise SystemExit(f"{where}: kind {a['kind']} takes {ACTION_TEXT[a['kind']]}, and only that")
        if a["kind"] == "run" and (not isinstance(a["command"], list) or not all(isinstance(x, str) for x in a["command"])
                                   or not a["command"]):
            raise SystemExit(f"{where}: command must be an argv list")
        if a["kind"] == "run" and (a["command"][0] != "python3" or len(a["command"]) < 2 or not SCRIPT.fullmatch(a["command"][1])):
            raise SystemExit(f"{where}: command must be python3 and a file under scripts/")
        if a["kind"] != "copy" and (not isinstance(a.get("limit_s"), int) or a["limit_s"] <= 0):
            raise SystemExit(f"{where}: limit_s must be a number of seconds")
        args = a.get("args")
        if not isinstance(args, dict):
            raise SystemExit(f"{where}: args must be a table of names and patterns")
        for name, pattern in args.items():
            try:
                re.compile(pattern)
            except (re.error, TypeError) as e:
                raise SystemExit(f"{where}: the pattern of {name} does not compile: {e}")
        if "rows" in a and a["rows"] not in args:
            raise SystemExit(f"{where}: rows names {a['rows']!r}, which is not one of its args")
        out.append(dict(a))
    return out


def page_actions():
    """The list as the page gets it, with no command and no prompt."""
    return [{k: a[k] for k in PAGE_ACTION if k in a} for a in actions()]


def improvements():
    """The [[improvement]] rows of config/improvements.toml, checked, in file order."""
    items, _ = _read(IMPROVEMENTS_FILE, "improvement")
    known = {p["id"] for p in parts()}
    out, seen = [], set()
    for n, r in enumerate(items, 1):
        where = f"{controls.rel(IMPROVEMENTS_FILE)} improvement {n}"
        extra = set(r) - set(IMPROVEMENT_FIELDS)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in IMPROVEMENT_FIELDS:
            if not isinstance(r.get(k), str) or not r[k].strip():
                raise SystemExit(f"{where}: {k} is missing")
        if not IMPROVEMENT_ID.match(r["id"]) or r["id"] in seen:
            raise SystemExit(f"{where}: id {r['id']!r} must be new, an i with two or three digits")
        seen.add(r["id"])
        if r["part"] not in known:
            raise SystemExit(f"{where}: part {r['part']!r} is not in {controls.rel(PARTS_FILE)}")
        out.append(dict(r))
    return out


def too_new(improvement, built):
    """True when an improvement from his words was added on the day of a page built at built, so its press waits
    for the next day's page. run_action.py refuses such a press and page_model.py offers none."""
    return (str(improvement.get("source") or "").lower().startswith("his words")
            and str(built or "")[:10] <= str(improvement.get("added") or ""))


def hold_via():
    """The found_via words that hold a row, from [hold] in config/actions.toml."""
    _, d = _read(ACTIONS_FILE, "action")
    return [str(v).lower() for v in (d.get("hold") or {}).get("radar_found_via", [])]


def hold_card():
    """The id of the card whose answer lifts the hold, so the page can point to it."""
    _, d = _read(ACTIONS_FILE, "action")
    return str((d.get("hold") or {}).get("card", ""))


def held(row, via=None):
    """Whether a tracker row is off Build and off the submit list until he answers the card on the
    built rows. Any row by its found_via, a Pipeline row at BUILT also by its missing apply link. The
    one reading of the hold: the build and the check of run_action.py both call it."""
    found = str(row.get("found_via") or "").lower()
    if any(v in found for v in (hold_via() if via is None else via)):
        return True
    return "radar_id" not in row and str(row.get("status") or "").strip().upper() == "BUILT" and not row.get("apply_url")


GAMBLING_MARK = re.compile(r"\bgambling:|values gate:\s*gambling|\bgambling (?:operator|company|role|platform)s?\b", re.I)
CRYPTO_MARK = re.compile(r"\bcrypto:", re.I)


def _patterns(key):
    try:
        return [p for p in controls.get(key, list) if isinstance(p, str)]
    except Exception:  # a switch that does not read flags nothing here, and its own check says why
        return []


def is_gambling(row):
    """Whether a tracker row is gambling, the one test the page and run_action.py share: the find's own flag
    (gambling: in its flags or notes, or a values gate that names gambling), or find.gambling_patterns on its company
    and role. A word in a note, such as no gambling, is no flag."""
    if GAMBLING_MARK.search(f"{row.get('flags') or ''} {row.get('notes') or ''}"):
        return True
    who = f"{row.get('company') or ''} {row.get('role') or ''}"
    return any(re.search(p, who, re.I) for p in _patterns("find.gambling_patterns"))


def gambling_mode():
    """values.gambling, his switch on the Settings tab: ask waits for his yes before a build, flag and build go ahead,
    skip never builds. A switch that does not read counts as ask, the careful one."""
    try:
        v = controls.get("values.gambling")
    except Exception:
        return "ask"
    return v if v in ("ask", "flag", "build", "skip") else "ask"


def gambling_asks(row):
    """Whether the page asks him before it builds this row: a gambling row while his switch says ask."""
    return gambling_mode() == "ask" and is_gambling(row)


FLAG_WORD = re.compile(r"\bflag", re.I)
CRYPTO_FLAGGED = re.compile(r"staking", re.I)  # a values flag on these words is crypto too, beside find.crypto_patterns
INVEST_FLAGGED = re.compile(r"brokerage|\binvest(?:ing|ment)\b", re.I)


def _flagged(row, extra):
    """Whether a sentence of the row's notes, gap, judge line, flags or sector names a flag and one of the words: a
    values flag such as VALUES FLAG: Earn is staking, or the judge's Crypto and brokerage flagged."""
    text = " ".join(str(row.get(k) or "") for k in ("notes", "gap_named", "why_it_fits", "flags", "sector"))
    return any(FLAG_WORD.search(s) and extra.search(s) for s in re.split(r"(?<=[.!?])\s+|\s*[|;]\s*", text))


def values_flag(row):
    """'crypto', 'investing' or '' for a tracker row, the values the canon builds with the flag stated. Crypto is the
    find's flag (crypto:), or find.crypto_patterns on its company, its role, a Radar row's flags, its sector, the judge's
    line (why_it_fits) and its gap, or a values flag that names one. Investing is a flag that names brokerage or
    investing, as the judge writes it. A word in the notes alone, such as a bank that also sells crypto, is no flag."""
    if CRYPTO_MARK.search(f"{row.get('flags') or ''} {row.get('notes') or ''}"):
        return "crypto"
    who = " ".join(str(row.get(k) or "") for k in ("company", "role", "flags", "sector", "why_it_fits", "gap_named"))
    pats = _patterns("find.crypto_patterns")
    if any(re.search(p, who, re.I) for p in pats):
        return "crypto"
    if pats and _flagged(row, re.compile("|".join(pats) + "|" + CRYPTO_FLAGGED.pattern, re.I)):
        return "crypto"
    return "investing" if _flagged(row, INVEST_FLAGGED) else ""


def is_crypto(row):
    """Whether a tracker row is crypto, digital assets or investing, built with the flag stated, as values_flag reads it."""
    return bool(values_flag(row))


def clean_path(f):
    """Whether f is a plain path from the repo folder: not absolute, no ~, no .. and no ./ on the way."""
    return bool(f) and not f.startswith(("/", "~")) and "\\" not in f and posixpath.normpath(f) == f and ".." not in PurePosixPath(f).parts


def may_edit(f):
    """Whether a session may edit this file for his words on a part. Case is ignored for what is
    refused, since a Mac folder ignores it, and a path with .. in it is never one a part names."""
    if not clean_path(f):
        return False
    low = f.casefold()
    if PurePosixPath(low).name.startswith("settings") or low == CANON.casefold():
        return False
    return low.startswith(EDITED_DIRS) or low in EDITED_FILES


def allowed(part):
    """The files of a part a session may edit for his words on it."""
    return [f for f in part["files"] if may_edit(f)]


def job_of(part):
    """The job whose schedule.<job>.enabled sits on this part, or None."""
    for k in part["switches"]:
        m = re.fullmatch(r"schedule\.(\w+)\.enabled", k)
        if m:
            return m.group(1)
    return None


def state_of(part, jobs):
    """On when the part's job runs or it has no job, off when its job's switches are off. A part may
    name its state when its job is only an extra."""
    if part.get("state"):
        return part["state"]
    job = next((j for j in jobs if j["job"] == job_of(part)), None)
    return "on" if job is None or str(job["runs"]).startswith("yes") else "off"


def _day(v):
    return str(v or "")[:10]


def _one(v, limit=None):
    import tracker
    return tracker.one_line(v, limit)


def ledger_dir():
    return run_job.LOGS / "actions"


def is_cut(entry, now=None):
    """A ledger entry that never closed: over 3 hours old, or a run action whose process is gone."""
    if entry.get("status") != "running":
        return False
    now = time.time() if now is None else now
    try:
        started = dt.datetime.strptime(str(entry.get("started")), "%Y-%m-%d %H:%M:%S").timestamp()
    except ValueError:
        return True
    if now - started > CUT_S:
        return True
    pid = entry.get("pid")  # an entry with no pid is judged by its age only, as os.kill(0, 0) left it on the Mac
    return entry.get("kind") == "run" and isinstance(pid, int) and pid > 0 and not portable.pid_alive(pid)


def ledger():
    """Every readable entry of logs/actions/, oldest press first. A file that does not read is left out."""
    out = []
    d = ledger_dir()
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(e, dict) and isinstance(e.get("id"), str):
            out.append(e)
    return sorted(out, key=lambda e: str(e.get("at") or ""))


def recent():
    """The last entries of the ledger as the page reads them, newest first, with only the fields it reads."""
    out = []
    for e in reversed(ledger()[-RECENT:]):
        cut = is_cut(e)
        out.append({"id": e["id"], "action": e.get("action", ""), "args": e.get("args") or {}, "at": e.get("at", ""),
                    "status": "cut" if cut else e.get("status", ""), "summary": CUT_OFF if cut else e.get("summary", ""),
                    "finished": e.get("finished", "")})
    return out


def part_changes():
    """The entries of config/part_changes.toml, oldest first: id, at, sha, note, on."""
    if not PART_CHANGES.exists():
        return []
    items, _ = _read(PART_CHANGES, "change")
    return [{k: str(c.get(k, "")) for k in ("id", "at", "sha", "note", "on")} for c in items if isinstance(c, dict)]


def waiting(folder):
    """[(part or None, body)] for each saved change whose at is not in config/part_changes.toml, oldest first."""
    base = Path(folder)
    d = base / PARTS if (base / PARTS).is_dir() else base
    if not d.exists():
        return []  # an empty collection writes no folder
    if not d.is_dir():
        raise SystemExit(f"{folder} is not a folder of saved part changes")
    files = list(d.glob("*.json"))
    if any(time.time() - f.stat().st_mtime > map_controls.STALE_S for f in files):
        raise SystemExit(f"{d} holds files from an earlier read. Read the changes into a new empty folder.")
    known = {p["id"]: p for p in parts()}
    done = {(c["id"], c["at"]) for c in part_changes()}
    out = []
    for doc_id, body in map_controls._docs(d):
        if body.get("status") != "waiting":
            continue
        at = map_controls.at_of(body)
        if (doc_id, at) in done:
            continue
        out.append((known.get(doc_id), dict(body, id=doc_id, at=at)))
    return sorted(out, key=lambda x: x[1]["at"])


def last_checks():
    """The rows of the last saved run of the checks, or none."""
    try:
        rows = json.loads((run_job.LOGS / "checks" / "last.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return rows if isinstance(rows, list) else []


def _flags(v):
    """A Radar row's flags, cut for the page with any gambling flag first, so the page still asks about it."""
    bits = [b.strip() for b in re.split(r"[|;]", str(v or "")) if b.strip()]
    first = sorted(bits, key=lambda b: not re.search("gambl", b, re.I))
    return _one("; ".join(first), 80) if any(re.search("gambl", b, re.I) for b in bits) else _one(v, 80)


def radar_rows(wb, today=None):
    """(open rows, how many are stale). Only the named fields: the rule of find.py radar, undecided
    and not past find.radar_stale_days. build() cuts them to RADAR_SHOWN for the page."""
    import tracker
    today = today or dt.date.today()
    stale_days = controls.get("find.radar_stale_days", int)
    fresh, stale = [], 0
    for d in tracker.rows(wb["Radar"]):
        if d.get("decision") or d.get("pipeline_id"):
            continue
        found = tracker.parse_date(d.get("date_found"))
        if isinstance(found, dt.datetime):
            found = found.date()
        if isinstance(found, dt.date) and (today - found).days > stale_days:
            stale += 1
            continue
        fresh.append(d)
    via = hold_via()
    order = {"High": 0, "Medium": 1, "Low": 2}
    fresh.sort(key=lambda d: (judged(d) is None, order.get(str(d.get("fit")), 3), -int(str(d.get("radar_id"))[1:] or 0)))
    rows = []
    for d in fresh:
        r = {"id": str(d.get("radar_id")), "date": _day(d.get("date_found")), "fit": _one(d.get("fit")),
             "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120),
             "location": _one(d.get("location"), 80), "flags": _flags(d.get("flags")),
             "url": str(d.get("posting_url") or ""), "held": held(d, via)}
        j = judged(d)
        rows.append(dict(r, judged=j) if j else r)
    return rows, stale


JUDGED = re.compile(r"^Judged (\d{4}-\d{2}-\d{2}): (clean|honest stretch|stretch|pass)\.\s*(.*)$", re.I | re.S)


def judged(d):
    """{on, verdict, line} when a judge wrote its verdict on the Radar row (tracker.py radar-verdict), or None."""
    m = JUDGED.match(" ".join(str(d.get("why_it_fits") or "").split()))
    return {"on": m.group(1), "verdict": m.group(2).lower(), "line": _one(m.group(3), 200)} if m else None


def counts():
    """The tracker's numbers for the tiles: ready, held, Radar open and not held, Radar held, new today, stale."""
    import tracker
    wb = tracker.load()
    ready, _, no_url = tracker.queue_rows(wb)
    radar, stale = radar_rows(wb)
    today = dt.date.today().isoformat()
    return {"ready": len(ready), "held": sum(held(r) for r in no_url), "radar": sum(not r["held"] for r in radar),
            "radar_held": sum(r["held"] for r in radar), "new_today": sum(r["date"] == today for r in radar), "stale": stale}


def _reviewer(notes):
    """What the row's notes record of the reviewer, or nothing."""
    m = REVIEWER.search(str(notes or ""))
    return _one(m.group(0), 120) if m else ""


def _pipeline_rows(wb):
    """Rows of Pipeline and Archive, with the sheet they are on."""
    import tracker
    return [dict(d, _sheet=sheet) for sheet in ("Pipeline", "Archive") for d in tracker.rows(wb[sheet])]


def _status(d):
    return str(d.get("status") or "").strip().upper()


def _boards():
    import find
    lists = {}
    for name, slug, _ in find.read_boards():
        lists.setdefault(name, []).append(slug)
    return [{"name": n, "slugs": lists[n]} for n in sorted(lists)]


def _files(found):
    """The text of each markdown file of a part, canon and the profile left out, since his history alone is 175 KB."""
    out = {}
    for p in found:
        for f in p["files"]:
            if f.endswith(".md") and f != CANON and not f.startswith("profile/") and f not in out and (ROOT / f).is_file():
                text = (ROOT / f).read_text(encoding="utf-8")
                out[f] = text if len(text) <= FILE_TEXT_MAX or f in RULE_FILES else text[:FILE_TEXT_MAX] + "\n\nThe rest is in the file."
    return out


def _built(rows):
    """Every BUILT row, newest first, with its panel scores and what is recorded of the reviewer."""
    built = sorted((d for d in rows if _status(d) == "BUILT" and d["_sheet"] == "Pipeline"),
                   key=lambda d: (_day(d.get("last_update")), int(d.get("id") or 0)), reverse=True)
    return [{"id": str(d.get("id")), "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120),
             "status": "BUILT", "scores": _one(d.get("panel_scores"), 240), "reviewer": _reviewer(d.get("notes")),
             "last_update": _day(d.get("last_update")), "apply_url": str(d.get("apply_url") or "")} for d in built]


def _to_build(rows, via):
    """The Pipeline rows Build can take that came in by hand: SCOUTED and TO BUILD, newest first."""
    found = sorted((d for d in rows if _status(d) in ("SCOUTED", "TO BUILD") and d["_sheet"] == "Pipeline"),
                   key=lambda d: (_day(d.get("last_update")), int(d.get("id") or 0)), reverse=True)
    return [{"id": str(d.get("id")), "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120), "status": _status(d),
             "flags": "gambling" if is_gambling(d) else "", "url": str(d.get("posting_url") or ""),
             "last_update": _day(d.get("last_update")), "held": held(d, via)} for d in found]


def _lean(r):
    """A Radar row for the page without a false held or empty flags, which the page reads as absent, so it stays under its size."""
    return {k: v for k, v in r.items() if not (k in ("held", "flags") and not v)}


# ---------- every application, and its full record beside the page ----------

APP_ROW = ("id", "company", "role", "status", "day", "chunk", "fit")  # the order of one row of apps(), so the page stays small
CHUNK = 60  # rows in one detail file
POSTING_MAX = 15000  # characters of a saved posting a detail carries
PANEL_MAX = 8000  # characters of a panel file a detail carries
TEXT_MAX = 40000  # characters of one outreach or letter file, enough for any of them
RADAR_STATUS, JUDGED_STATUS = "RADAR", "JUDGED"


def _id_key(i):
    """Radar rows after Pipeline and Archive rows, each by number."""
    s = str(i)
    return (s.startswith("R"), int(re.sub(r"\D", "", s) or 0))


def _open_radar(wb):
    """Every open Radar row: no decision and no Pipeline id, stale or not."""
    import tracker
    return [d for d in tracker.rows(wb["Radar"]) if not d.get("decision") and not d.get("pipeline_id")]


def _app_rows(wb):
    """[(id, sheet, row)] of every Pipeline, Archive and open Radar row, in chunk order."""
    out = [(str(d.get("id")), d["_sheet"], d) for d in _pipeline_rows(wb)]
    out += [(str(d.get("radar_id")), "Radar", d) for d in _open_radar(wb)]
    return sorted(out, key=lambda x: _id_key(x[0]))


def apps(wb):
    """The one list of every application as the page carries it: one short row each, in APP_ROW order.
    The chunk names the detail file apps/<chunk>.json that holds its full record."""
    out = []
    for n, (i, sheet, d) in enumerate(_app_rows(wb)):
        if sheet == "Radar":
            j = judged(d)
            row = [i, _one(d.get("company"), 60), _one(d.get("role"), 90), JUDGED_STATUS if j else RADAR_STATUS,
                   _day(d.get("date_found")), n // CHUNK, _one(d.get("fit"), 12)]
        else:
            row = [i, _one(d.get("company"), 60), _one(d.get("role"), 90), _status(d) or "NO STATUS",
                   _day(d.get("sent_date")) or _day(d.get("date_added")), n // CHUNK, _one(d.get("verdict"), 20)]
        out.append(row)
    return out


def mails():
    """{tracker row id: [mail]} from logs/replies/mails.jsonl, which replies.py match --write appends, deduped by
    mail id. A line that does not read is left out, and no file means no mail lines."""
    p = run_job.LOGS / "replies" / "mails.jsonl"
    out, seen = {}, set()
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for line in lines:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or m.get("row") in (None, "") or m.get("id") in seen:
            continue
        seen.add(m.get("id"))
        out.setdefault(str(m["row"]), []).append({"date": _day(m.get("date")), "kind": _one(m.get("kind"), 30),
                                                  "from": _one(m.get("from"), 80), "subject": _one(m.get("subject"), 160),
                                                  "wrote": m.get("wrote") if isinstance(m.get("wrote"), dict) else None})
    for v in out.values():
        v.sort(key=lambda m: m["date"])
    return out


def unplaced():
    """The mails of logs/replies/mails.jsonl that the read could not place on one row and kept likely rows for,
    newest first: [{id, date, kind, from, subject, maybe}]. Home asks Which role is this? about them."""
    p = run_job.LOGS / "replies" / "mails.jsonl"
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out, seen = [], set()
    for line in lines:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or m.get("id") in seen or not m.get("id"):
            continue
        seen.add(m.get("id"))
        maybe = [str(r) for r in m.get("maybe") or [] if isinstance(r, (int, str))] if isinstance(m.get("maybe"), list) else []
        if m.get("row") in (None, "") and maybe:
            out.append({"id": str(m["id"]), "date": _day(m.get("date")), "kind": _one(m.get("kind"), 30),
                        "from": _one(m.get("from"), 120), "subject": _one(m.get("subject"), 200), "maybe": maybe})
    return sorted(out, key=lambda m: m["date"], reverse=True)


def _inside(path):
    """The file a tracker cell names, when it sits inside the repo, else None. A path outside it, such as
    ~/Downloads, is never read."""
    v = str(path or "").strip()
    if not v or v.upper() == "NONE":
        return None
    p = (Path(v).expanduser() if v.startswith(("/", "~")) else ROOT / v)
    try:
        p = p.resolve()
        p.relative_to(ROOT.resolve())
    except (OSError, ValueError):
        return None
    return p


def _text(p, limit):
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return t if len(t) <= limit else t[:limit] + "\n\nThe rest is in the file."


def _braced(s, i):
    """(the text inside the braces that open at s[i], the index after them)."""
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def tex_clean(s):
    """LaTeX text as plain words: links keep their words, bold keeps its words, commands go."""
    s = re.sub(r"(?<!\\)%.*", "", s)
    s = re.sub(r"\\href\{[^{}]*\}\{([^{}]*)\}", r"\1", s)
    for _ in range(3):
        s = re.sub(r"\\(?:textbf|textit|emph|underline|text|mbox|textsc|small|large|footnotesize)\{([^{}]*)\}", r"\1", s)
    s = s.replace("\\textperiodcentered{}", "·").replace("\\textperiodcentered", "·")
    for a, b in (("\\&", "&"), ("\\%", "%"), ("\\$", "$"), ("\\#", "#"), ("\\_", "_"), ("~", " "), ("\\\\", "\n")):
        s = s.replace(a, b)
    s = re.sub(r"\\[A-Za-z]+\*?(\[[^\]]*\])?", "", s).replace("{", "").replace("}", "")
    return "\n".join(" ".join(x.split()) for x in s.splitlines()).strip()


def letter_text(tex):
    """The letter as he reads it: each paragraph and each bullet, in order, without the header."""
    body = tex.split("\\begin{document}", 1)[-1]
    body = re.sub(r"(?<!\\)%.*", "", body)
    out, i = [], 0
    for m in re.finditer(r"\\lettercontent\{|\\item\b", body):
        if m.start() < i:
            continue
        if m.group(0).startswith("\\lettercontent"):
            inner, i = _braced(body, m.end() - 1)
            out.append(tex_clean(inner))
        else:
            end = re.search(r"\\item\b|\\end\{itemize\}", body[m.end():])
            stop = m.end() + end.start() if end else len(body)
            out.append("- " + tex_clean(body[m.end():stop]))
            i = stop
    return "\n\n".join(x for x in out if x.strip("- ").strip())


def cv_summary(tex):
    """The headline and the tailored summary of a CV made by scripts/build_cv.py, as plain words."""
    body = tex.split("\\makecvtitle", 1)[-1]
    head = re.search(r"\\bfseries\s+(.*?)\}\\end\{center\}", body, re.S)
    small = body.find("\\small{")
    summary = tex_clean(_braced(body, small + len("\\small"))[0]) if small >= 0 else ""
    return "\n\n".join(x for x in (tex_clean(head.group(1)) if head else "", summary) if x)


def _tex_of(p):
    """The .tex source beside a built PDF, or the file itself."""
    if p is None:
        return None
    t = p.with_suffix(".tex")
    return t if t.is_file() else (p if p.is_file() and p.suffix == ".tex" else None)


def _cell(v):
    """A tracker cell as text for the record. A formula is left out, a date reads as its day."""
    import tracker
    if v in (None, ""):
        return ""
    if isinstance(v, (dt.date, dt.datetime)):
        return _day(v.isoformat())
    s = str(v)
    if s.startswith("="):
        return ""
    d = tracker.parse_date(s)
    return d.isoformat() if isinstance(d, dt.date) and re.match(r"^\d{4}-\d{2}-\d{2}( 00:00:00)?$", s) else s


def _file(path, text, **extra):
    return dict({"path": controls.rel(path), "text": text}, **extra)


def detail(sheet, d, sent_mails=()):
    """The full record of one row: every tracker field, the links, the timeline, its texts and its mails."""
    import tracker
    if sheet == "Radar":
        fields = {k: _cell(d.get(k)) for k in tracker.RADAR_COLS}
        j = judged(d)
        timeline = [{"date": _day(d.get("date_found")), "what": f"Found on {fields.get('found_via') or 'a board'}"}]
        if j:
            timeline.append({"date": j["on"], "what": f"Judged {j['verdict']}. {j['line']}"})
        out = {"sheet": sheet, "fields": fields, "posting_url": str(d.get("posting_url") or ""), "apply_url": "",
               "timeline": timeline, "judged": j}
        _saved_posting(out, d)
        return out
    fields = {k: _cell(d.get(k)) for k in tracker.PIPELINE_COLS}
    out = {"sheet": sheet, "fields": fields, "posting_url": str(d.get("posting_url") or ""),
           "apply_url": str(d.get("apply_url") or ""), "reviewer": _reviewer(d.get("notes"))}
    timeline = [{"date": _day(d.get("date_added")), "what": "Added to the tracker"}]
    if d.get("sent_date"):
        timeline.append({"date": _day(d.get("sent_date")), "what": f"Sent{(' through ' + fields['channel']) if fields.get('channel') else ''}"})
    if fields.get("confirmation"):
        c = fields["confirmation"]
        timeline.append({"date": c[:10] if re.match(r"\d{4}-\d{2}-\d{2}", c) else _day(d.get("sent_date")), "what": f"Confirmation: {_one(c, 200)}"})
    for m in sent_mails:
        timeline.append({"date": m["date"], "what": f"Mail, {m['kind'] or 'reply'}: {m['subject']}" + (f" from {m['from']}" if m["from"] else "")})
    if d.get("last_update"):
        timeline.append({"date": _day(d.get("last_update")), "what": f"Last update, status {_status(d) or 'none'}"})
    out["timeline"] = sorted((t for t in timeline if t["date"]), key=lambda t: t["date"])
    out["mails"] = list(sent_mails)
    o = _inside(d.get("outreach_file"))
    if o and o.is_file():
        out["outreach"] = _file(o, _text(o, TEXT_MAX))
    letter = _tex_of(_inside(d.get("cover_letter_file")))
    if letter:
        out["letter"] = _file(letter, letter_text(_text(letter, 200000)))
    cv = _cv_path(d)
    cv_tex = _tex_of(cv)
    if cv_tex:
        out["cv"] = _file(cv_tex, cv_summary(_text(cv_tex, 200000)), pdf=controls.rel(cv))
    folder = _folder(d, out.get("outreach", {}).get("text", ""))
    if folder:
        posting = next((f for f in sorted(folder.glob("job_posting*")) if f.is_file()), None)
        if posting:
            out["posting"] = _file(posting, _text(posting, POSTING_MAX))
        panel = folder / "panel.md"
        if panel.is_file():
            out["panel"] = _file(panel, _text(panel, PANEL_MAX))
    _saved_posting(out, d)
    return out


def _cv_path(d):
    """The CV a row names. One in an old batch upload folder or outside the repo, such as ~/Downloads, reads as
    the build's own cv/main_<build_slug>.pdf when its source or PDF is there. Read side only, the tracker keeps
    its cell."""
    v = str(d.get("cv_file") or "").strip()
    slug = str(d.get("build_slug") or "").strip()
    if slug and re.fullmatch(r"[A-Za-z0-9_.-]+", slug) and ".." not in slug and (
            "/_batch" in v or v.startswith(("/", "~"))):
        own = ROOT / "cv" / f"main_{slug}.pdf"
        if own.is_file() or own.with_suffix(".tex").is_file():
            return own
    return _inside(v)


POSTING_HEAD = 3000  # characters at the top of a saved posting where its link is looked for
_POSTINGS = {}


def _url_key(url):
    """A posting link as one key: a LinkedIn listing by its job id, any other without its query and last slash."""
    u = str(url or "").strip()
    m = re.search(r"linkedin\.com/jobs/view/(?:[^/?#]*-)?(\d+)", u)
    if m:
        return f"linkedin:{m.group(1)}"
    u = re.sub(r"[?#].*$", "", u).rstrip("/").lower()
    return re.sub(r"^https?://(www\.)?", "", u) if u.startswith("http") else ""


def postings():
    """{link key: saved posting}, from the links at the top of each documents/applications/*/job_posting* file.
    A link two folders name is left out, so a posting is never put on the wrong role. Read once per build."""
    if APPLICATIONS in _POSTINGS:
        return _POSTINGS[APPLICATIONS]
    seen = {}
    for f in sorted(APPLICATIONS.glob("*/job_posting*")):
        if not f.is_file():
            continue
        try:
            head = f.read_text(encoding="utf-8", errors="replace")[:POSTING_HEAD]
        except OSError:
            continue
        for url in set(re.findall(r"https?://[^\s)>\]\"'`]+", head)):
            k = _url_key(url)
            if k:
                seen.setdefault(k, set()).add(f)
    _POSTINGS[APPLICATIONS] = {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}
    return _POSTINGS[APPLICATIONS]


def _saved_posting(out, d):
    """A record with no saved posting of its own gets the one a saved posting file names by its link."""
    if "posting" in out:
        return
    for url in (d.get("posting_url"), d.get("apply_url")):
        f = postings().get(_url_key(url))
        if f:
            out["posting"] = _file(f, _text(f, POSTING_MAX))
            return


APPLICATIONS = ROOT / "documents" / "applications"


def _folder(d, outreach):
    """The saved application folder of a row: its build_slug, or the folder its outreach file names."""
    slug = str(d.get("build_slug") or "").strip()
    named = re.findall(r"documents/applications/([A-Za-z0-9_.-]+)/", outreach or "")
    for name in ([slug] if slug else []) + named:
        if name and ".." not in name and (APPLICATIONS / name).is_dir():
            return APPLICATIONS / name
    return None


def details(wb):
    """{chunk number: {row id: detail}}, the files apps/<chunk>.json beside the page."""
    by_row = mails()
    _POSTINGS.clear()
    out = {}
    for n, (i, sheet, d) in enumerate(_app_rows(wb)):
        out.setdefault(n // CHUNK, {})[i] = detail(sheet, d, by_row.get(i, []) if sheet != "Radar" else [])
    return out


# ---------- timers ----------

LATE_GRACE_H = 2  # a job is late when its last run is older than its cadence and this


def cadence_h(when):
    """The longest gap in hours between a job's runs, read from its time ("daily at 08:30", "hourly", "weekly on
    Monday", "every 6 hours"), or None when it has no fixed cadence. A job that runs every few hours inside a window
    ("every 3 hours from 08:00 to 22:00") waits overnight, from its last run of the day to the first of the next."""
    w = str(when or "").lower()
    m = re.search(r"every (\d+) hours?", w)
    if m:
        n = int(m.group(1))
        win = re.search(r"from (\d{1,2}):(\d{2}) to (\d{1,2}):(\d{2})", w)
        if n and win:
            start, end = int(win.group(1)) * 60 + int(win.group(2)), int(win.group(3)) * 60 + int(win.group(4))
            if 0 <= start < end <= 24 * 60:
                last = start + (end - start) // (n * 60) * n * 60  # the last run of the day
                return max(n, -(-(24 * 60 - last + start) // 60))
        return n
    if "hourly" in w or "every hour" in w:
        return 1
    if "weekly" in w or "every week" in w:
        return 7 * 24
    if "daily" in w or "every day" in w:
        return 24
    return None


def last_start(job):
    """The time of the job's last run, from the start lines of its logs, or None."""
    for f in sorted((run_job.LOGS / job).glob("????-??-??.log"), reverse=True):
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        found = re.findall(rf"^== (\d{{4}}-\d{{2}}-\d{{2}} \d{{2}}:\d{{2}}):\d{{2}} {re.escape(job)} ", text, re.M)
        if found:
            return dt.datetime.strptime(found[-1], "%Y-%m-%d %H:%M")
    return None


def _when_text(t):
    return f"{t.day} {t.strftime('%b')}" if t else ""


def timers(now=None):
    """One row per job of run_job.py: {job, on, timer, cadence_h, last, late, line}. A job is late when it is on,
    has a timer made, and its last run is older than its cadence and LATE_GRACE_H hours."""
    now = now or dt.datetime.now()
    out = []
    for job, spec in run_job.JOBS.items():
        try:
            on, _ = run_job.switched_on(job)
        except Exception:  # a switch that does not read counts as off here, and the switch check says why
            on = False
        hours = cadence_h(spec.get("when"))
        last = last_start(job)
        timer = bool(spec.get("made"))
        late = bool(on and timer and hours and (last is None or now - last > dt.timedelta(hours=hours + LATE_GRACE_H)))
        if last is None and late:
            made = str(spec.get("made") or "")
            late = not made or now - dt.datetime.fromisoformat(made) > dt.timedelta(hours=hours + LATE_GRACE_H)
        line = (f"{job} has not run since {_when_text(last)}" if last else f"{job} has never run") if late else ""
        out.append({"job": job, "on": bool(on), "timer": timer, "cadence_h": hours,
                    "last": last.strftime("%Y-%m-%d %H:%M") if last else "", "late": late, "line": line})
    return out


def late_line(rows=None):
    """One sentence on the timers that did not run on time, or nothing."""
    late = [r["line"] for r in (timers() if rows is None else rows) if r["late"]]
    if not late:
        return ""
    return ("Timers are late: " if len(late) > 1 else "A timer is late: ") + ", ".join(late) + "."


def _stage_notes(found, radar, built_n, scored, ready, sent, rooms, boards):
    checks = last_checks()
    passed = sum(c.get("result") == "pass" for c in checks)
    n = lambda k, one, many=None: f"{k} {one if k == 1 else (many or one)}"
    return {"find": n(sum(len(b["slugs"]) for b in boards), "company", "companies"),
            "judge": f"{sum(not r['held'] for r in radar)} to judge", "build": f"{built_n} built", "panel": f"{scored} scored",
            "review": f"{built_n} built", "submit": f"{ready} ready", "replies": f"{sent} sent",
            "interview": n(rooms, "room", "rooms"),
            "profile": n(sum(p["stage"] == "profile" for p in found), "part", "parts"),
            "system": f"{passed} of {len(checks)} checks" if checks else "no check yet"}


def press_reads(today=None):
    """What the page needs to say when a press runs, read the way scripts/run_action.py reads it: used, today's Claude
    lines that count against the day's cap ({day, claude}, run_action.used_today), and back_days, the days of presses
    a Pickup read takes (run_action.BACK_DAYS), so a press older than that drops out of both reads."""
    import run_action  # here, since run_action imports this file
    day = today or dt.date.today().isoformat()
    return {"used": {"day": day, "claude": run_action.used_today(day)}, "back_days": run_action.BACK_DAYS}


def build():
    """DATA.work. The shape is in the docstring of scripts/control_page.py."""
    import tracker
    wb = tracker.load()
    found = parts()
    jobs = run_job.jobs_state()
    radar, stale = radar_rows(wb)
    via = hold_via()
    ready, parked, no_url = tracker.queue_rows(wb)
    rows = _pipeline_rows(wb)
    sent = [d for d in rows if d.get("sent_date") not in (None, "")]
    rooms = [{"id": str(d.get("id")), "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120), "status": "INTERVIEW",
              "last_update": _day(d.get("last_update")), "next_action": _one(d.get("next_action"), 240)}
             for d in rows if _status(d) == "INTERVIEW"]
    all_built = [d for d in rows if _status(d) == "BUILT" and d["_sheet"] == "Pipeline"]
    boards = _boards()
    notes = _stage_notes(found, radar, len(all_built), sum(bool(d.get("panel_scores")) for d in all_built),
                         len(ready), len(sent), len(rooms), boards)
    return {
        "stages": [{"id": s, "name": name, "note": notes[s]} for s, name in STAGES],
        "parts": [dict(p, allowed=allowed(p), state=state_of(p, jobs)) for p in found],
        "actions": page_actions(),
        "improvements": improvements(),
        "radar": [_lean(r) for r in radar[:RADAR_SHOWN]],
        "radar_total": len(radar),
        "radar_held": sum(r["held"] for r in radar),
        "radar_stale": stale,
        "ready": [{"id": str(d.get("id")), "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120),
                   "ats": _one(d.get("ats")), "apply_url": str(d.get("apply_url") or ""), "status": "BUILT"} for d in ready],
        "parked": [{"id": str(d.get("id")), "company": _one(d.get("company"), 80), "role": _one(d.get("role"), 120),
                    "ats": tracker.tenant_of(d), "apply_url": str(d.get("apply_url") or ""), "status": "BUILT",
                    "held": held(d, via)} for d in parked],
        "held": sum(held(d, via) for d in no_url),
        "hold_card": hold_card(),
        "to_build": _to_build(rows, via),
        "built": _built(rows),
        "built_total": len(all_built),
        "sent_total": len(sent),
        "rooms": rooms,
        "boards": boards,
        "files": _files(found),
        "recent": recent(),
        **press_reads(),
        "part_changes": part_changes(),
        "apps": apps(wb),
        "app_row": list(APP_ROW),
        "timers": timers(),
    }


# ---------- record ----------

def commit_files(sha):
    """The files one commit changed, or None when sha is not a commit of this repo."""
    if not SHA.fullmatch(sha) or run_job.git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}") is None:
        return None
    out = run_job.git("show", "--name-only", "--format=", sha)
    return None if out is None else [f for f in out.splitlines() if f.strip()]


def cmd_record(args):
    gone = args[4:] == ["--gone"]
    if len(args) != 4 + gone:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    part_id, at, sha, note = args[:4]
    known = {p["id"] for p in parts()}
    if (part_id in known) == gone:
        print(f"record: the part {part_id!r} is {'still' if gone else 'not'} in {controls.rel(PARTS_FILE)}"
              + ("" if gone else ". Record a change whose part left with --gone."), file=sys.stderr)
        return 1
    if not re.match(r"^\d{4}-\d{2}-\d{2}T", at):
        print(f"record: {at!r} is not the at the change was saved with", file=sys.stderr)
        return 1
    if any(c["id"] == part_id and c["at"] == at for c in part_changes()):
        print(f"{part_id} at {at} is already recorded.")
        return 0
    if not gone and sha != NO_COMMIT:
        changed = commit_files(sha)
        if changed is None:
            print(f"record: {sha!r} is not a commit of this repo. Commit the change first, or give none when no file changed.", file=sys.stderr)
            return 1
        part = next(p for p in parts() if p["id"] == part_id)
        outside = [f for f in changed if f not in allowed(part) and f != IMPROVEMENTS_REL
                   and not (part_id == WORDS_PART and f in SWITCH_FILES)]
        if outside:
            print(f"record: commit {sha} changed {', '.join(outside)}, which this part may not edit. Nothing was recorded.", file=sys.stderr)
            return 1
    if not PART_CHANGES.exists():
        PART_CHANGES.write_text(HEADER, encoding="utf-8")
    q = lambda s: json.dumps(str(s), ensure_ascii=False)
    with open(PART_CHANGES, "a", encoding="utf-8") as f:
        f.write(f"\n[[change]]\nid = {q(part_id)}\nat = {q(at)}\nsha = {q(sha)}\non = {q(dt.date.today().isoformat())}\nnote = {q(note)}\n")
    part_changes()  # it still parses
    print(f"{part_id} recorded as applied. Commit {controls.rel(PART_CHANGES)} with the run's other files, then build and "
          "publish the control page.")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["record"]:
        return cmd_record(argv[1:])
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
