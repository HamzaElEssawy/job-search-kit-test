#!/usr/bin/env python3
"""The work data of the control page: the catalogue of his system, the closed list of actions, the open improvements, every application and its detail.

Usage
  python3 scripts/map_work.py record <id> <at> <sha> <note>          log one change to a part as applied, sha "none" when no file changed
  python3 scripts/map_work.py record <id> <at> <sha> <note> --gone   log one whose part left the catalogue

A library as well. scripts/control_page.py imports it. build() is the model's work, read from config/parts.toml,
config/actions.toml, config/improvements.toml, config/part_changes.toml, config/boards/, the tracker and
logs/actions/. parts(), actions() and improvements() stop with one line on a field that is unknown or wrong.
apps() is the one list of every Pipeline, Archive and open Radar row, small enough to ride in the page, and
details() is the full record of each, written beside the page in chunk files the page fetches when a row opens.
scripts/page_model.py adds the rest of each record to the same files. A record reads its links on the read side
only: a CV in an old batch folder or in ~/Downloads reads as the build's own cv/main_<build_slug>.pdf when there
is one, and a row with no saved posting of its own gets the saved posting file whose top names its link.
A row whose message file lies in network/, his notes on people, keeps the path of it and no text: no word of a
people file rides in a record (in_people(), and tests/test_real_page.py holds it on his real records).
A row at a status that ends a role carries no next step in its record. Its old next_action rides only as history,
under before_it_closed as "Its last to-do, before it closed: <the line>" (closed_todo()), so the role chat and the
page never read it as a to-do. The tracker keeps its cell, since no old row is rewritten.
timers() says which job that is on has not run on time, and which waits since nothing runs it on its own.
mail_waits() says what the mail read needs before it can run, or nothing.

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
import usage_facts  # noqa: E402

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
                 "limit_s", "writes_tracker", "refuse_held", "says", "timer_ok", "does", "chrome", "uses", "why_chat"}
ACTION_TEXT = {"run": "command", "claude": "prompt", "copy": "line"}
PAGE_ACTION = ("id", "label", "part", "kind", "needs_claude", "args", "from", "line", "rows", "timer_ok", "does", "chrome",
               "uses", "why_chat")  # never command or prompt
IMPROVEMENT_FIELDS = ("id", "part", "title", "gains", "test", "source", "added")
RECENT = 20  # ledger entries the page gets, a day's at actions.daily_cap. Older results reach it live from actions_done
RADAR_SHOWN = 60  # open Radar rows Home gets in full, judged first, then best fit and newest. Applications lists every one
FILE_TEXT_MAX = 16000  # characters of one file the page carries, the rest stays in the file, so the page stays under its size
SKILL_DIR = ".claude/skills/job-application-assistant/"
RULE_FILES = tuple(SKILL_DIR + f for f in ("05-cv-templates.md", "06-cover-letter-templates.md", "03-writing-style.md", "09-voice.md"))
# the files Settings, Your rules, shows read only: they ride whole in files.json, which loads only when one opens
CUT_S = 3 * 3600  # a ledger entry still running after this reads as cut off
LIVE_CUT_S = 24 * 3600  # a claude line whose chat's process still lives reads as cut off after this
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
        extra = set(r) - set(PART_TEXT) - set(PART_LISTS) - set(PART_OPTIONAL) - {PART_UNPROVEN}
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        if PART_UNPROVEN in r:  # what no test or run has shown about it yet, and who can show it (B2 of T27)
            r = dict(r, **{PART_UNPROVEN: _unproven(r[PART_UNPROVEN], where)})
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
        for k in ("id", "label", "part", "kind", "does"):  # does is the line under each button in Settings, Agents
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
        uses = a.get("uses")  # what a press uses of the Claude plan, by what it does (usage_facts.USES)
        if not isinstance(uses, str) or not uses.strip():
            raise SystemExit(f"{where}: uses is missing")
        if uses not in usage_facts.USES:
            raise SystemExit(f"{where}: uses is {uses!r}, it must be one of {', '.join(usage_facts.USES)}")
        if a["kind"] == "claude" and uses == "none":
            raise SystemExit(f"{where}: kind claude uses short, long or heaviest, since each starts Claude")
        if a["kind"] != "claude" and uses != "none":
            raise SystemExit(f"{where}: kind {a['kind']} uses none, since it starts no Claude")
        why = a.get("why_chat")  # why a chat runs it and no timer, for a press that changes the system's files
        if "why_chat" in a and (not isinstance(why, str) or not why.strip() or "\n" in why or a["timer_ok"]
                                or a["kind"] != "claude"):
            raise SystemExit(f"{where}: why_chat is one line, on a claude action no timer runs")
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
        extra = set(r) - set(IMPROVEMENT_FIELDS) - set(IMPROVEMENT_OPTIONAL)
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        for k in IMPROVEMENT_FIELDS + tuple(k for k in IMPROVEMENT_OPTIONAL if k in r):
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
    for the next day's page. run_action.py refuses such a press and page_system.py offers none."""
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
    """A ledger entry that never closed. A claude line that recorded the Claude session that claimed it ("session",
    {"pid", "started"}) is cut when that session's process is gone, so a task chat of nine hours is not offered again
    while it works. In the Claude app one process may hold many chats, so a live process does not prove the chat
    lives: such a line is also cut after LIVE_CUT_S, a day. Any other entry is cut when over 3 hours old, and a run
    action when its process is gone."""
    if entry.get("status") != "running":
        return False
    now = time.time() if now is None else now
    try:
        started = dt.datetime.strptime(str(entry.get("started")), "%Y-%m-%d %H:%M:%S").timestamp()
    except ValueError:
        return True
    s = entry.get("session")
    if entry.get("kind") == "claude" and isinstance(s, dict) and isinstance(s.get("pid"), int) and s["pid"] > 0:
        return now - started > LIVE_CUT_S or not run_job._same_process(s["pid"], s.get("started"))
    if now - started > CUT_S:
        return True
    pid = entry.get("pid")  # an entry with no pid is judged by its age only, as os.kill(0, 0) left it on the Mac
    return entry.get("kind") == "run" and isinstance(pid, int) and pid > 0 and not portable.pid_alive(pid)


def local_day():
    """Today on the Mac's clock. radar_rows, not_pressed_again, press_reads, record and the cap count of
    scripts/run_action.py (used_today) read it when they are given no day. Tests pin it, so a test that reads its day
    after them holds when a run crosses midnight (F1 of the check of T27 session 5)."""
    return dt.date.today()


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
    """The last entries of the ledger as the page reads them, newest first, with only the fields it reads. due says
    what a due line ran (due_of), so the page names it Read my mail or The weekly read (DUE_NAMES)."""
    out = []
    for e in reversed(ledger()[-RECENT:]):
        cut = is_cut(e)
        out.append({"id": e["id"], "action": e.get("action", ""), "args": e.get("args") or {}, "at": e.get("at", ""),
                    "status": "cut" if cut else e.get("status", ""), "summary": CUT_OFF if cut else e.get("summary", ""),
                    "finished": e.get("finished", ""), "due": due_of(e)})
    return out


# What a due line of scripts/run_action.py was due for, by the one name of its job (T27 session 4, B3): the morning read
# of his mail and the read of each week. A due line is no press of his, so the page names it by this and says the press
# timer ran it. store.js DUE_WORDS holds the same two names, and a test holds them equal.
DUE_NAMES = {"mail": "Read my mail", "diag": "The weekly read"}


def due_of(entry):
    """What a ledger entry was due for, mail or diag, when a due line made it and no press of his, else ''."""
    d = entry.get("due")
    return d if isinstance(d, str) and d in DUE_NAMES else ""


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
    today = today or local_day()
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
CLOSED_KEY = "before_it_closed"  # the key of a closed row's record that holds its old next step, as history
CLOSED_TODO = "Its last to-do, before it closed"  # the words that line opens with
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
    newest first: [{id, date, kind, from, subject, maybe, said}]. Home asks Which role is this? about them. said is the
    sentence of the mail that decides it, on one line, as the read saved it (replies.said_of), or '' when it saved none,
    so the page can show it once under the mail's title, which names the kind, the sender and the subject. A mail he
    said is about none of his roles (replies.NO_ROLE, his None of these) is left out, so Home asks no more about it."""
    import replies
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
        if m.get("row") in (None, "") and maybe and not m.get(replies.NO_ROLE):
            out.append({"id": str(m["id"]), "date": _day(m.get("date")), "kind": _one(m.get("kind"), 30),
                        "from": _one(m.get("from"), 120), "subject": _one(m.get("subject"), 200), "maybe": maybe,
                        "said": _one(m.get("said") if isinstance(m.get("said"), str) else "", replies.SAID_MAX)})
    return sorted(out, key=lambda m: m["date"], reverse=True)


# ---------- what is not done yet and what is not proven yet (B2 of T27, session 4), each read from its one home ----------

PART_UNPROVEN = "unproven"  # the optional field of a part: [{what, by, home, timer}], what no test or run has shown about it yet
UNPROVEN_FIELDS = ("what", "by", "home", "timer")
UNPROVEN_REF = re.compile(r"^[A-Za-z0-9-]{1,20}$")  # the card or the task a by names after card: or task:
# Who can show an unproven line, the closed list of by. page_system.PROVES words each one for the page, in this order,
# and a test holds the two equal. card and task name one, as card:<id> or task:<id>.
UNPROVEN_BY = ("app-chat", "timer-run", "you", "friend", "nobody", "card", "task")
IMPROVEMENT_OPTIONAL = ("waits",)  # what an improvement waits on, one plain sentence: config/improvements.toml says it
AGAIN_DAYS = 14  # the days a press that failed or was cut stays not done yet, as long as the page reads a press


def _unproven(v, where):
    """A part's unproven lines, checked: a list of {what, by, home, timer}, each what plain text, said once on the part,
    by a kind of UNPROVEN_BY, card:<id> or task:<id>, and home and timer true or false (false when left out). home
    keeps the line out of the starter kit, since only his own records hold it. timer says the line is about a timer
    already made, so the page holds it back while none is made (page_system.not_proven). It stops with one line on
    anything else."""
    if not isinstance(v, list):
        raise SystemExit(f"{where}: unproven must be a list of {{what, by}} tables")
    out = []
    for n, u in enumerate(v, 1):
        at = f"{where}: unproven line {n}"
        if not isinstance(u, dict):
            raise SystemExit(f"{at} is not a {{what, by}} table")
        extra = sorted(set(u) - set(UNPROVEN_FIELDS))
        if extra:
            raise SystemExit(f"{at} holds {', '.join(extra)}, and unproven takes what, by, home and timer")
        what, by = u.get("what"), u.get("by")
        if not isinstance(what, str) or not what.strip():
            raise SystemExit(f"{at}: unproven what must be text that is not empty")
        kind, sep, ref = str(by if isinstance(by, str) else "").partition(":")
        named = kind in ("card", "task")
        if kind not in UNPROVEN_BY or named != bool(sep) or (named and not UNPROVEN_REF.match(ref)):
            raise SystemExit(f"{at}: unproven by is {by!r}, and it is one of {', '.join(k for k in UNPROVEN_BY if k not in ('card', 'task'))}, "
                             "card:<id> or task:<id>")
        for flag in ("home", "timer"):
            if not isinstance(u.get(flag, False), bool):
                raise SystemExit(f"{at}: unproven {flag} must be true or false")
        if any(x["what"] == what.strip() for x in out):
            raise SystemExit(f"{at}: unproven says {what.strip()!r} twice on this part")
        out.append({"what": what.strip(), "by": str(by), "home": u.get("home", False), "timer": u.get("timer", False)})
    return out


# What he wrote or chose as an answer, by the args of config/actions.toml, left out of the key of a press in Not done yet:
# on any action his day, his notes, his words, the way it goes in and his yes to a gambling role, and also the answer of
# What happened and the role he picked for a mail. What names the thing a press acts on stays in the key. A test holds
# every arg of the file to one side or the other.
AGAIN_ANSWERS = {"": ("date", "notes", "words", "mode", "gambling_ok"), "outcome": ("what",), "mail-row": ("row",)}
AGAIN_ROUND = re.compile(r"^Round of ([^.]{1,30})\.")  # the round at the head of the notes, as roundOf of store.js reads it


def not_pressed_again(today=None, now=None):
    """Each press that failed or was cut in the last AGAIN_DAYS days and that no later press overtook, newest first:
    the newest ledger entry of each key, whose status is failed or which still runs past its time (is_cut). The key is
    the action and what the press acts on: its row, its round, its part, its job, its task, its improvement, its finding,
    its link or its mail. What he wrote or chose as an answer is left out (AGAIN_ANSWERS), so a later answer of What
    happened on the same row, or the same cancel in other words, overtakes a failed one. A build of one part keeps its
    part, since a failed CV build is not done by a letter build. An empty arg counts as left out, as run_action reads it.
    The page's own key, actKey of store.js, tells two presses apart for the state of their buttons. It too leaves out
    date and notes and keeps the round at the head of the notes, so the two agree there, and a test holds them so. It
    keeps his other words and answers, since the button of each answer draws its own press. A due line is left out,
    since the press timer runs it again by itself, and so is a Make this timer press for a job that rides on the press
    timer now, which is no longer needed (page_data.GONE). page_system.not_done checks each one against its rows as
    they stand now. [{id, action, args, status: failed or cut, day, at, summary}]"""
    today = today or local_day()
    since, until = (today - dt.timedelta(days=AGAIN_DAYS)).isoformat(), today.isoformat()
    newest = {}
    for e in ledger():  # oldest press first, so the last of each press stays
        if due_of(e):
            continue
        args = e.get("args") if isinstance(e.get("args"), dict) else {}
        action = str(e.get("action") or "")
        answers = AGAIN_ANSWERS[""] + AGAIN_ANSWERS.get(action, ())
        key = {k: v for k, v in args.items() if k not in answers and v not in ("", None)}
        rd = AGAIN_ROUND.match(str(args.get("notes") or ""))
        if rd:
            key["round"] = rd.group(1)
        newest[(action, json.dumps(key, sort_keys=True))] = e
    out = []
    for e in newest.values():
        cut = is_cut(e, now)
        status = "cut" if cut else str(e.get("status") or "")
        args = dict(e.get("args") or {}) if isinstance(e.get("args"), dict) else {}
        day = str(e.get("finished") or (e.get("started") if cut else "") or e.get("at") or "")[:10]
        if status not in ("failed", "cut") or not since <= day <= until:
            continue
        if e.get("action") == "make-timer" and run_job.rides(str(args.get("job") or "")):
            continue
        out.append({"id": str(e.get("id")), "action": str(e.get("action") or ""), "args": args, "status": status, "day": day,
                    "at": str(e.get("at") or ""), "summary": CUT_OFF if cut else _one(e.get("summary"), 240)})
    return sorted(out, key=lambda x: (x["day"], x["at"]), reverse=True)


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


def _rel(p):
    """A file of a row as the record names it, by its place in the repo. _inside() gives the file where it really
    is, so a repo folder reached through a link, such as a Mac temp folder under /var, is matched where it really
    is too, and the record never holds a whole path for a file inside the repo."""
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        pass
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except (OSError, ValueError):
        return controls.rel(p)


def _file(path, text, **extra):
    return dict({"path": _rel(path), "text": text}, **extra)


PEOPLE = "network"  # the folder of his notes on people. No word of a file in it rides with the page.


def in_people(path):
    """Whether a repo path lies in network/, his notes on people. Case is ignored, since a Mac folder ignores it."""
    parts = PurePosixPath(str(path or "")).parts
    return bool(parts) and parts[0].casefold() == PEOPLE


def _people_file(p):
    """Whether a file _inside() found lies in network/, read from where it really is, so a .. or a link on the
    way does not hide it."""
    try:
        return in_people(p.resolve().relative_to(ROOT.resolve()).as_posix())
    except (OSError, ValueError):
        return False


def closed_todo(d, fields):
    """The history line of a closed row's old next step, "Its last to-do, before it closed: <the line>", or "". A row at
    a status that ends a role (tracker.FINAL_STATUSES) is no one's to-do, so its next_action leaves fields here, in the
    record only, and the tracker keeps its cell. A line that says the row waits on them goes with no history, as
    tracker.end_next_step drops it when a write ends a role. Changes fields in place."""
    import tracker
    old = fields.get("next_action") or ""
    if _status(d) not in tracker.FINAL_STATUSES or not old:
        return ""
    fields["next_action"] = ""
    return "" if tracker.THEIR_MOVE.match(old) else f"{CLOSED_TODO}: {_one(old)}"


CANCEL_LINE = "Round cancelled or moved"  # how a record's timeline opens the line of a round they cancelled or moved


def cancel_line(said, words=""):
    """The timeline line of a round marked cancelled or moved (tracker.CANCEL_KEY), "Round cancelled or moved: <the
    round>.", then "In your words: <his words>" when he wrote any. said and words are read as one line each."""
    said, words = _one(said, 200).rstrip(" ."), _one(words, 300)
    return f"{CANCEL_LINE}: {said}." + (f" In your words: {words}" if words else "")


def cancelled_rounds(cell):
    """[(the round, its mark {at, said})] of each round of a rounds cell marked cancelled or moved, in the order they
    were written. A cell that does not read has none."""
    import tracker
    try:
        rounds = tracker.parse_rounds(cell)
    except ValueError:
        return []
    return [(r, r[tracker.CANCEL_KEY]) for r in rounds if tracker.is_cancelled(r)]


def detail(sheet, d, sent_mails=()):
    """The full record of one row: every tracker field, the links, the timeline, its texts and its mails. A closed
    row's old next step rides only as history, under CLOSED_KEY (closed_todo). A round they cancelled or moved shows
    in the timeline on the day he said so, as cancelled, with his words (cancel_line)."""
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
    history = closed_todo(d, fields)
    out = {"sheet": sheet, "fields": fields, "posting_url": str(d.get("posting_url") or ""),
           "apply_url": str(d.get("apply_url") or ""), "reviewer": _reviewer(d.get("notes"))}
    if history:
        out[CLOSED_KEY] = history
    timeline = [{"date": _day(d.get("date_added")), "what": "Added to the tracker"}]
    if d.get("sent_date"):
        timeline.append({"date": _day(d.get("sent_date")), "what": f"Sent{(' through ' + fields['channel']) if fields.get('channel') else ''}"})
    if fields.get("confirmation"):
        c = fields["confirmation"]
        timeline.append({"date": c[:10] if re.match(r"\d{4}-\d{2}-\d{2}", c) else _day(d.get("sent_date")), "what": f"Confirmation: {_one(c, 200)}"})
    for m in sent_mails:
        timeline.append({"date": m["date"], "what": f"Mail, {m['kind'] or 'reply'}: {m['subject']}" + (f" from {m['from']}" if m["from"] else "")})
    for r, mark in cancelled_rounds(d.get("rounds")):
        timeline.append({"date": mark["at"], "what": cancel_line(r["said"], mark["said"])})
    if d.get("last_update"):
        timeline.append({"date": _day(d.get("last_update")), "what": f"Last update, status {_status(d) or 'none'}"})
    out["timeline"] = sorted((t for t in timeline if t["date"]), key=lambda t: t["date"])
    out["mails"] = list(sent_mails)
    o = _inside(d.get("outreach_file"))
    named = ""  # the text of the outreach file, read here for the folder it names and stored only below
    if o and o.is_file():
        named = _text(o, TEXT_MAX)
        # A message file in his notes on people keeps its path and no text: the record says where the message is,
        # and page_model shows one line in its place.
        out["outreach"] = {"path": _rel(o)} if _people_file(o) else _file(o, named)
    letter = _tex_of(_inside(d.get("cover_letter_file")))
    if letter:
        out["letter"] = _file(letter, letter_text(_text(letter, 200000)))
    cv = _cv_path(d)
    cv_tex = _tex_of(cv)
    if cv_tex:
        out["cv"] = _file(cv_tex, cv_summary(_text(cv_tex, 200000)), pdf=_rel(cv))
    folder = _folder(d, named)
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
RIDE = "pickup"  # the job a riding job runs inside: the press timer (interface 1 of T27 session 2)
RUN_TAKES_H = 2  # a run of the press timer counts as one that left a due job undone once it started this long ago,
                 # so a run still at work is never read as a miss
# Each job by the name of its agent in config/agents.toml, one name a job, so a late line and the agent card agree.
# A test holds the two equal.
JOB_NAMES = {"sweep": "Mark no response", "find": "Find roles", "apply": "Apply what you saved", "pickup": "Run what you pressed",
             "diagnose": "Weekly read", "replies": "Read my mail"}
# What keeps a timer running, said once under The press timer and under a timer of its own. Its home is the fact timer-open
# of config/usage_facts.toml, with its source and day, and tests/test_usage_facts.py holds each of its sentences to it.
# The days a timer missed are read over the last MISSED_DAYS, today among them.
KEEP_LINE = "It runs only while the Claude app is open and the computer awake. One missed run comes when the app opens or the computer wakes."
MISSED_DAYS = 7
MAIL_CARD = "gmail-replies"  # the Setup card of a starter kit that links Gmail (kit/templates/config/setup.toml)
CHROME_CARD = "chrome-forms"  # the Setup card of a starter kit that adds Claude in Chrome, a step of each agent with a
                              # press that needs Chrome (page_system._agent_steps, K3 of T27 session 5)


def cadence_h(when):
    """The longest gap in hours between a job's runs, read from its time ("daily at 08:30", "hourly", "weekly on
    Monday", "every 6 hours", "daily, with the press timer's first run"), or None when it has no fixed cadence, as
    "with each run of the press timer". A job that runs every few hours inside a window ("every 3 hours from 08:00 to
    22:00") waits overnight, from its last run of the day to the first of the next."""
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


def _log_lines(job):
    """(time, word, the lines after it until the next) of every marked line of a job's logs, oldest first, where word
    is what follows the job's name: start, done, failed, on."""
    out = []
    for f in sorted((run_job.LOGS / job).glob("????-??-??.log")):
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        marks = list(re.finditer(rf"^== (\d{{4}}-\d{{2}}-\d{{2}} \d{{2}}:\d{{2}}):\d{{2}} {re.escape(job)} (\w+)", text, re.M))
        for i, m in enumerate(marks):
            tail = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
            out.append((dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M"), m.group(2), tail))
    return out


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


def last_done(job):
    """The time of the job's last run that ended done, from its logs, or None. A run that failed did not do its work."""
    done = [t for t, word, _ in _log_lines(job) if word == "done"]
    return done[-1] if done else None


def press_runs():
    """The times the press timer ran, from the start lines of logs/pickup, oldest first. A run that found itself off,
    was refused or was skipped ran nothing, so it is left out. The runs of 13 and 14 Nov at 11:09 were skipped for a
    held lease (S1 of T27 session 5). The missed days of _missed read every start line on their own."""
    return [t for t, word, tail in _log_lines(RIDE)
            if word == "start" and not re.search(r"^(?:off|refused|skipped):", tail, re.M)]


def _mailbox():
    try:
        return controls.get("replies.mailbox", str).strip()
    except Exception:  # a switch that does not read is no mailbox, and the switch check says why
        return ""


def mail_waits():
    """What the mail read needs before it can run, as one line, or "" when it can: the Setup card that links Gmail
    still open, as a starter kit holds it, or no mailbox yet, as scripts/replies.py query reads it. The page shows
    this line in place of a button that would read the mail, and the timers read the mail read as waiting on it."""
    try:
        card = next((c for c in map_controls.setup_cards() if c.get("id") == MAIL_CARD), None)
    except (Exception, SystemExit):  # a setup file that does not read: the check of the setup cards says why
        card = None
    if card:
        return f"waits until Gmail is linked, on Settings, Setup: {card.get('title') or 'Read the replies in your Gmail'}"
    return mailbox_waits()


def mailbox_waits():
    """The half of mail_waits that holds his own press of the mail read too: no mailbox yet, as scripts/replies.py query
    reads it, as one line, or "" once one is set. run_action.check_doc holds such a press with it. The open card that
    links Gmail holds no press, since the press is how Gmail gets linked (the breaker of T27 session 5)."""
    if controls.unset(_mailbox()):  # said on the page, in the box that holds it, so no chat asks it (K5 of T27 session 5)
        return ("waits until you say which address your replies come to, in the box "
                f"{map_controls.label_of('replies.mailbox')} on Settings, Controls")
    return ""


def last_of(job):
    """The time a job last did its work, or None. The mail read is its record (replies.last_read: its at, or its day
    at 00:00). The Monday read is its newest file of findings, logs/diagnose/<day>.json, at 00:00 of that day, or a
    start line of its own timer, whichever is newer. A job with steps is its last run that ended done. Any other job
    is its last start line."""
    if job == "replies":
        import replies
        try:
            r = replies.last_read()
        except ValueError:  # a record that does not read: the check Replies from Gmail says why
            return None
        if not r:
            return None
        try:
            return dt.datetime.strptime(str(r.get("at") or ""), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return dt.datetime.fromisoformat(r["day"])
    if job == "diagnose":
        days = [f.stem for f in (run_job.LOGS / job).glob("????-??-??.json")]
        made = dt.datetime.fromisoformat(max(days)) if days else None
        started = last_start(job)
        return max((t for t in (made, started) if t), default=None)
    if (run_job.JOBS.get(job) or {}).get("steps"):
        return last_done(job)
    return last_start(job)


def _when_text(t):
    return f"{t.day} {t.strftime('%b')}" if t else ""


def _switched(job):
    try:
        on, _ = run_job.switched_on(job)
    except Exception:  # a switch that does not read counts as off here, and the switch check says why
        on = False
    return bool(on)


def _first_at(when):
    """The first time of day a timer runs, read from its time ("every 3 hours from 08:00 to 22:00", "daily at 08:30"),
    or None when it names none."""
    m = re.search(r"\b(?:from|at) (\d{1,2}):(\d{2})\b", str(when or ""))
    return dt.time(int(m.group(1)), int(m.group(2))) if m and int(m.group(1)) < 24 and int(m.group(2)) < 60 else None


def _missed(job, ride, on, timer_on, now, start_days):
    """The days of the last MISSED_DAYS, oldest first, on which the timer a job runs on has no start line, as
    YYYY-MM-DD (A5 of T27 session 4). A job that rides runs on the press timer: any start line of the press timer is
    a run of it, and so is a start line of the job's own, as an old task of its own still leaves. Any start line
    counts, whatever came of it: an on time run, a catch-up after the computer woke, a run skipped for a held lease,
    and a run that found itself off, which is no miss. No day before the timer was made counts, and today counts only
    once its first run plus RUN_TAKES_H passed. A job that is off now, a ride on a press timer that is off or not
    made, a timer with no made day and a timer that runs less often than daily miss nothing."""
    host = ride or job
    spec = run_job.JOBS.get(host) or {}
    hours = cadence_h(spec.get("when"))
    if not on or (ride and not timer_on) or not spec.get("made") or not hours or hours > 24:
        return []
    try:
        made = dt.date.fromisoformat(str(spec["made"])[:10])
    except ValueError:  # a made day that does not read: no day can be said missed
        return []
    first, today = _first_at(spec.get("when")), now.date()
    ran = start_days(host) | (start_days(job) if ride else set())
    out = []
    for n in range(MISSED_DAYS - 1, -1, -1):
        day = today - dt.timedelta(days=n)
        if day < made or day in ran:
            continue
        if day == today and (first is None or now < dt.datetime.combine(today, first) + dt.timedelta(hours=RUN_TAKES_H)):
            continue
        out.append(day.isoformat())
    return out


def timers(now=None):
    """One row per job of run_job.py: {job, name, on, timer, ride, cadence_h, last, late, waits, line, missed, keep,
    week}.

    timer is a timer of its own made (made in run_job.JOBS, read from config/timers.toml). ride is "pickup" when the job
    runs inside the press timer and needs no timer of its own. A job that is off is neither late nor waiting.
    A job with a timer of its own is late when its last run is older than its cadence and LATE_GRACE_H hours.
    A riding job is late only against the press timer's runs: when the press timer ran after the job became due (its
    last run, last_of, plus its cadence and LATE_GRACE_H) without running it, that run having started RUN_TAKES_H
    hours ago or more. A job with no cadence is never late.
    A job waits, and is never read as on schedule, when it is on with no timer and no ride, when it rides on a press
    timer that is off or not made, and, for the mail read, while it cannot read the mail (mail_waits).
    line says the one that is late or waits, in plain words, else "".
    missed is the days of the last 7 with no run of the timer it runs on (_missed), keep the line on what keeps a
    timer running (KEEP_LINE), the same on every row, and week, for a weekly job with a record of its week, {at, how}
    of this week's run as run_job._week_done reads it, a catch-up on Tuesday among them, else None (T27 session 4, A5)."""
    now = now or dt.datetime.now()
    timer_made = bool((run_job.JOBS.get(RIDE) or {}).get("made"))
    timer_on = _switched(RIDE)
    runs = None
    starts = {}

    def start_days(job):
        if job not in starts:
            starts[job] = {t.date() for t, word, _ in _log_lines(job) if word == "start" and t <= now}
        return starts[job]

    out = []
    for job, spec in run_job.JOBS.items():
        on = _switched(job)
        name = JOB_NAMES.get(job, job)
        hours = cadence_h(spec.get("when"))
        ride = RIDE if spec.get("ride") == RIDE and job != RIDE else ""
        last = last_of(job) if ride else last_start(job)
        timer = bool(spec.get("made"))
        late, waits, line = False, False, ""
        if on and ride:
            held = mail_waits() if job == "replies" else ""
            if held:
                waits, line = True, f"{name} {held}"
            elif not timer_made or not timer_on:
                waits, line = True, f"{name} rides on the press timer, which is {'off' if timer_made else 'not made yet'}"
            elif hours:
                runs = press_runs() if runs is None else runs
                due = last + dt.timedelta(hours=hours + LATE_GRACE_H) if last else None
                late = any((due is None or t > due) and now - t >= dt.timedelta(hours=RUN_TAKES_H) for t in runs if t <= now)
                if late:
                    line = (f"{name} has not run since {_when_text(last)}, though the press timer ran after it was due" if last
                            else f"{name} has never run, though the press timer ran")
        elif on and timer and hours:
            late = last is None or now - last > dt.timedelta(hours=hours + LATE_GRACE_H)
            if last is None and late:
                made = str(spec.get("made") or "")
                late = not made or now - dt.datetime.fromisoformat(made) > dt.timedelta(hours=hours + LATE_GRACE_H)
            if late:
                line = f"{name} has not run since {_when_text(last)}" if last else f"{name} has never run"
        elif on and not timer:
            waits, line = True, f"{name} is on with no timer, so it runs only when a chat runs it"
        week = run_job._week_done(job, now.date()) if spec.get("week_record") else None
        out.append({"job": job, "name": name, "on": on, "timer": timer, "ride": ride, "cadence_h": hours,
                    "last": last.strftime("%Y-%m-%d %H:%M") if last else "", "late": late, "waits": waits, "line": line,
                    "missed": _missed(job, ride, on, timer_on, now, start_days), "keep": KEEP_LINE,
                    "week": {"at": week[0], "how": week[1]} if week else None})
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
    day = today or local_day().isoformat()
    return {"used": {"day": day, "claude": run_action.used_today(day)}, "back_days": run_action.BACK_DAYS}


def build():
    """The model's work. The shape is in the docstring of scripts/control_page.py."""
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
        "mail_waits": mail_waits(),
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
        f.write(f"\n[[change]]\nid = {q(part_id)}\nat = {q(at)}\nsha = {q(sha)}\non = {q(local_day().isoformat())}\nnote = {q(note)}\n")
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
