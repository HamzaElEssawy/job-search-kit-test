#!/usr/bin/env python3
"""Job search tracker: the single source of truth is job_search_tracker.xlsx.

Every read and write of the tracker goes through this script. Never edit the
workbook by hand-writing cells from another tool: the column contract below is
what /scrape, /apply and /interview rely on.

Set TRACKER_XLSX to work on another copy of the workbook (tests do this).
The follow-up and no-response days come from [replies] in config/controls.toml.
Writes hold a lock on <workbook>.lock from load to save, and each save is
atomic (temp file in the same folder, then a rename).

Sheets
  Dashboard  live counts (formulas, recalculated by Excel on open)
  Pipeline   one row per role that has been triaged or acted on
  Radar      scraped roles waiting for triage (from /scrape)
  Archive    CLOSED / PARKED / final-outcome rows moved out of Pipeline
  Protocol   standing decisions and open questions (not history)
  History    every resume file ever built (from ~/Downloads), for "did we apply there before?"
  Lists      dropdown values (hidden)

Usage
  python3 scripts/tracker.py list [--sheet Pipeline] [--status SENT]
  python3 scripts/tracker.py find <company> [<role>]
  python3 scripts/tracker.py exists <company> <role>        # exit 0 if tracked anywhere
  python3 scripts/tracker.py exists <url>                     # exit 0 and print ids if the URL is tracked
  python3 scripts/tracker.py show <id>                        # one row from any sheet (584, R12)
  python3 scripts/tracker.py queue [found_via text]           # BUILT rows that have an apply_url
  python3 scripts/tracker.py yours                            # rows whose next_action starts YOURS:, by tenant
  python3 scripts/tracker.py count                            # sends and replies by month and by found_via
  python3 scripts/tracker.py outcomes                         # sends and replies by lane, CV preset, ATS tier and route
  python3 scripts/tracker.py keys                             # company|role keys for dedup (all sheets)
  python3 scripts/tracker.py add  company="X" role="Y" status=SCOUTED lane="Lane 2" ...
  python3 scripts/tracker.py update <id> status=SENT sent_date=2026-09-11 ...
                             # status=SENT and no sent_date in the call or the row: today, marked approximate in notes
                             # an Archive row set to REPLIED, INTERVIEW or OFFER moves back to Pipeline
  python3 scripts/tracker.py radar-add company="X" role="Y" posting_url=... fit=High ...
  python3 scripts/tracker.py promote <radar_id>               # Radar row -> Pipeline (status SCOUTED)
  python3 scripts/tracker.py radar-decide <radar_id> decision=pass   # an open Radar row -> Pass, kept as a record
  python3 scripts/tracker.py radar-verdict <radar_id> fit=High verdict="clean. <one line>"   # a judge's verdict on an open Radar row
  python3 scripts/tracker.py sent <id> sent_date=2026-11-04 [field=value ...]   # he sent it: an open Radar row is promoted first
  python3 scripts/tracker.py outcome <id> what=REJECTED [words="..."] [day=2026-11-04]   # What happened on a role
  python3 scripts/tracker.py round-add <id> words="..." [day=2026-11-04]   # one round of a room, in his words
  python3 scripts/tracker.py send-mode <id> mode=you          # how a role not yet sent goes in
  python3 scripts/tracker.py pass <id> [day=2026-11-05]       # he passed on a Pipeline role not built yet: PARKED
  python3 scripts/tracker.py archive <id>                     # Pipeline row -> Archive
  python3 scripts/tracker.py due                              # SENT rows whose follow-up is due
  python3 scripts/tracker.py sweep [--dry-run]                # SENT past replies.no_response_days, no news -> NO RESPONSE, archived
  python3 scripts/tracker.py protocol                         # print standing rules
  python3 scripts/tracker.py protocol-set rule="NAME" detail="..."   # add or replace a rule
  python3 scripts/tracker.py protocol-del rule="NAME"
  python3 scripts/tracker.py history-scan [dir]               # index resume files (default ~/Downloads)
  python3 scripts/tracker.py format                           # re-apply styling, widths, dropdowns
  python3 scripts/tracker.py migrate                          # add missing header cells to Pipeline, Archive and Radar

The two last columns of Pipeline, Archive and Radar, added on 4 Nov for the control page:
  send_mode  how a role goes in, one of SEND_MODES, set by his flip on the page (send-mode). Blank means
             the page reads it from the apply link.
  rounds     the rounds of a room as a JSON list of {"at": "YYYY-MM-DD", "said": "<words>", "by": "record" or "you"},
             oldest first. round-add and outcome append his words as he wrote them, by you. When they write to
             a room (INTERVIEW or OFFER before the write) whose cell is empty, its round on record goes in first:
             next_action, dated by the row's last_update before the write, by record, so it keeps its own day.
             An outcome on a room that adds no round, such as Next round with no words, carries it the same way.
             An empty next_action or the line I sent my answer writes (ANSWERED_NEXT) carries nothing. A round
             written before by was added has at and said alone and still reads.
A workbook from before has neither. It still loads, and sent, outcome, round-add and send-mode add them at
the end of the header row, as migrate does, before they write. add and update refuse a value off the list.

pass is Pass on a Pipeline row set aside (SCOUTED) or to build (TO BUILD): status PARKED, one dated line in notes,
and next_action cleared, since nothing waits. Any other stage is refused with one plain line. radar-decide is its twin
on an open Radar row.

outcome maps What happened on the page to the tracker by OUTCOMES: REPLIED, INTERVIEW, OFFER, REJECTED and
WITHDRAWN set that status, ENDED sets CLOSED, NEXT sets INTERVIEW, and ANSWERED keeps the status. NEXT and
INTERVIEW with his words add them as a round, and with no words add no round. ANSWERED on a replied row sets
next_action to ANSWERED_NEXT, since nothing waits on him. A room (INTERVIEW or OFFER) keeps its next_action,
since that line holds its next round, and gets the note alone. A row that comes to a room from another stage
leaves its next_action behind, since it held the to-do of that stage and no round, so round-add never carries it
in as the round on record. Its note keeps that to-do. Their news, REPLIED, INTERVIEW, NEXT or OFFER,
clears a next_action that says the row waits on them (THEIR_MOVE), such as the line I sent it writes, since
the move is his again. Each outcome adds one dated line to notes, with his words when no round took them. An
open Radar row is promoted to Pipeline first, since he applied himself. A row in a stage the outcome does not
start from, or already there, is refused with one plain line and nothing is written. A rejected role whose
company comes back takes REPLIED or INTERVIEW, and an Archive row that takes one moves back to Pipeline.

queue lists only what Claude may submit. A BUILT row whose send_mode is you or email (HIS_SEND) is his to
send, so it is parked like a row whose next_action starts YOURS:, and 08-submit.md never submits it.
"""
import datetime as dt
import json
import os
import re
import stat
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import portable
from controls import LIMITS, get as control  # config/controls.toml holds every switch

ROOT = Path(__file__).resolve().parent.parent
XLSX = Path(os.environ.get("TRACKER_XLSX") or ROOT / "job_search_tracker.xlsx").expanduser().resolve()
LOCK = XLSX.with_name(XLSX.name + ".lock")
MIGRATE_HINT = "run: python3 scripts/tracker.py migrate"

# Column contract. Append new columns at the END of a list so older rows stay aligned.
# Archive takes its columns from its own header row, which carries PIPELINE_COLS too
# (cmd_migrate adds any that are missing to both sheets).
PIPELINE_COLS = [
    "id", "date_added", "company", "role", "sector", "lane", "geo", "cv_preset",
    "found_via", "posting_url", "company_url", "posted_date", "deadline",
    "fit_rating", "verdict", "gap_named", "status", "channel", "contact_person",
    "cv_file", "cover_letter_file", "build_slug", "sent_date", "follow_up_due",
    "days_since_sent", "last_update", "next_action", "notes", "outreach_file",
    "apply_url", "ats", "submitted_by", "confirmation", "panel_scores",
    "send_mode", "rounds",
]
RADAR_COLS = [
    "radar_id", "date_found", "fit", "lane", "company", "role", "location",
    "cv_preset", "posted_date", "deadline", "posting_url", "found_via",
    "why_it_fits", "flags", "decision", "pipeline_id", "recruiter_search", "team_search",
    "send_mode", "rounds",
]
PROTOCOL_COLS = ["rule", "set_on", "detail"]
HISTORY_COLS = ["file_date", "target", "file_name", "format", "path", "pipeline_id"]

STATUSES = ["SCOUTED", "TO BUILD", "BUILT", "SENT", "REPLIED", "INTERVIEW", "OFFER",
            "HIRED", "OFFER DECLINED", "REJECTED", "NO RESPONSE", "WITHDRAWN", "PARKED", "CLOSED"]
FINAL_STATUSES = {"HIRED", "OFFER DECLINED", "REJECTED", "NO RESPONSE", "WITHDRAWN", "PARKED", "CLOSED"}
LANES = ["Lane 1", "Lane 2", "Lane 3"]
VERDICTS = ["clean", "honest stretch", "stretch", "pass"]
FITS = ["High", "Medium", "Low"]
DECISIONS = ["", "Build", "Promote", "Later", "Pass"]
ME = ROOT / "config" / "me.toml"


def cv_presets(path=None):
    """The CV header presets: the names in [cv.presets] of config/me.toml, in its order. A file that
    names none gives HOME and REMOTE, the kit template's two."""
    try:
        with open(path or ME, "rb") as f:
            names = list(((tomllib.load(f).get("cv") or {}).get("presets") or {}).keys())
    except (OSError, tomllib.TOMLDecodeError):
        names = []
    return names or ["HOME", "REMOTE"]


PRESETS = cv_presets()  # build_cv.py reads the same table for each preset's place and phone
# update warns (never refuses) when one of these is outside its list. fit_rating is not checked.
ENUMS = {"lane": LANES, "verdict": VERDICTS, "cv_preset": PRESETS, "status": STATUSES}
POSITIVE_REPLIES = {"REPLIED", "INTERVIEW", "OFFER", "HIRED", "OFFER DECLINED"}
REOPEN_STATUSES = {"REPLIED", "INTERVIEW", "OFFER"}  # an Archive row set to one of these moves back
COUNT_LEGEND = "Positive = REPLIED, INTERVIEW, OFFER, HIRED or OFFER DECLINED. Rejected = REJECTED."
NOT_RECORDED, NO_LINK = "not recorded", "no link"  # what outcomes shows for a blank cell and a row with no url
TIERS = ("green", "amber", "red")  # ats.GREEN, AMBER, RED
TIER_NOTE = "Green: Claude can submit. Amber: one step from you. Red: an account wall. Unknown: we cannot name the ATS, or all we hold is the LinkedIn listing."
OUTCOME_NOTE = "A small sample. Replies count only what reached the tracker. Positive is a reply, interview or offer as the row stands today, and it can sit on a row with no send date. These are rows, so a company on two rows counts twice."
ROUTES = (("LinkedIn", "linkedin"), ("WhatsApp", "whatsapp"), ("Email", "email"), ("Email", "@"), ("Recruiter", "recruiter"))  # channel is free text, first match names the route

# How a role goes in, as the page's How it goes in flip names it, and the line he reads for each.
SEND_MODES = ("chrome", "chrome-step", "you", "email", "check")
SEND_MODE_LINES = {"chrome": "Claude sends this in Chrome", "chrome-step": "Claude sends this, and you do one step",
                   "you": "you send this", "email": "you send this by email", "check": "Claude checks this at build"}
HIS_SEND = ("you", "email")  # the send modes where he sends the role himself, so the queue parks it
ROUND_KEYS = ("at", "said")  # every round has these, and a round written since 4 Nov evening also has by
ROUND_BY = ("record", "you")  # by: the booked round carried in from next_action, or a round in his words
WORDS_MAX = 3000  # his words from the page, as the press's pattern holds them
CELL_MAX = 32000  # Excel keeps 32,767 characters in one cell, so a write that would pass this is refused
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def is_day(v):
    """A real day written YYYY-MM-DD. The shape alone lets 2026-13-45 through, and a later line that reads it
    as a date would then fail after the tracker is saved."""
    if not isinstance(v, str) or not DAY.fullmatch(v):
        return False
    try:
        dt.date.fromisoformat(v)
    except ValueError:
        return False
    return True

NOT_SENT = ("SCOUTED", "TO BUILD", "BUILT")
AFTER_SENT = ("SENT", "NO RESPONSE", "REPLIED", "INTERVIEW", "OFFER")
ROOMS = ("INTERVIEW", "OFFER")  # the rows a round can be added to
ANSWERED_NEXT = "None. A reply comes by mail."  # nothing waits on him: the line Mark sent writes too
# A next_action that says the row waits on them. page_model.THEIR_MOVE reads the same pattern (a test holds them equal).
THEIR_MOVE = re.compile(r"^\s*(?:none\b|nothing (?:to do|waits)|wait(?:s|ing)? (?:on|for)\b|awaiting\b|on hold\b)", re.I)
THEIR_NEWS = ("REPLIED", "INTERVIEW", "OFFER")  # an outcome that sets one of these hands the move back to him
# What happened on a role: what -> (the status it sets, or None to keep it, the statuses it starts from, his word for it)
OUTCOMES = {
    # a rejected role whose company comes back: its reply or invite reopens it (T18, 5 Nov)
    "REPLIED": ("REPLIED", ("SENT", "NO RESPONSE", "REJECTED"), "Replied"),
    "INTERVIEW": ("INTERVIEW", ("SENT", "NO RESPONSE", "REPLIED", "REJECTED"), "Interview"),
    "NEXT": ("INTERVIEW", ("SENT", "NO RESPONSE", "REPLIED", "INTERVIEW"), "Next round"),
    "OFFER": ("OFFER", ("SENT", "NO RESPONSE", "REPLIED", "INTERVIEW"), "Offer"),
    "REJECTED": ("REJECTED", AFTER_SENT, "Rejected"),
    "WITHDRAWN": ("WITHDRAWN", AFTER_SENT, "Withdrawn"),
    "ENDED": ("CLOSED", AFTER_SENT, "Ended"),
    "ANSWERED": (None, ("REPLIED", "INTERVIEW", "OFFER"), "Answered"),
}
STATUS_LABELS = {"REPLIED": "Replied", "INTERVIEW": "Interview", "OFFER": "Offer", "REJECTED": "Rejected",
                 "WITHDRAWN": "Withdrawn", "CLOSED": "Closed", "SENT": "Sent"}
# Where a row stands, as a refusal says it: "Qover is rejected, so nothing changed."
STATUS_PHRASES = {
    "SCOUTED": "is still to decide", "TO BUILD": "is still to build", "BUILT": "is built and not sent",
    "SENT": "is sent and has no reply yet", "NO RESPONSE": "is at no response", "REPLIED": "has replied",
    "INTERVIEW": "is at interview", "OFFER": "has an offer", "HIRED": "is hired", "OFFER DECLINED": "is an offer you declined",
    "REJECTED": "is rejected", "WITHDRAWN": "is withdrawn", "PARKED": "is parked", "CLOSED": "is closed",
}

DATE_COLS = {"date_added", "posted_date", "deadline", "sent_date", "follow_up_due",
             "last_update", "date_found"}
URL_COLS = {"posting_url", "company_url", "recruiter_search", "team_search", "apply_url"}
FILE_COLS = {"cv_file", "cover_letter_file", "path", "outreach_file"}
FOLLOW_UP_DAYS = control("replies.follow_up_days", int)
NO_RESPONSE_DAYS = control("replies.no_response_days", int)  # SENT with no news this long -> NO RESPONSE (the candidate, 2026-09-11)

WIDTHS = {
    "id": 6, "radar_id": 8, "date_added": 11, "date_found": 11, "company": 24,
    "role": 38, "sector": 16, "lane": 8, "geo": 20, "location": 22, "cv_preset": 8,
    "found_via": 14, "posting_url": 30, "company_url": 26, "posted_date": 11,
    "deadline": 11, "fit_rating": 8, "fit": 8, "verdict": 13, "gap_named": 40,
    "status": 12, "channel": 16, "contact_person": 20, "cv_file": 22,
    "cover_letter_file": 22, "build_slug": 14, "sent_date": 11, "follow_up_due": 11,
    "days_since_sent": 8, "last_update": 11, "next_action": 34, "notes": 60,
    "why_it_fits": 50, "flags": 30, "decision": 10, "pipeline_id": 9,
    "rule": 30, "set_on": 11, "detail": 120, "outreach_file": 24, "recruiter_search": 18, "team_search": 18,
    "file_date": 11, "target": 34, "file_name": 50, "format": 7, "path": 40,
    "apply_url": 30, "ats": 14, "submitted_by": 10, "confirmation": 30, "send_mode": 11, "rounds": 50,
}
HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
STATUS_COLORS = {
    "SENT": "DDEBF7", "INTERVIEW": "C6EFCE", "OFFER": "A9D08E", "HIRED": "70AD47",
    "REPLIED": "E2EFDA", "SCOUTED": "FFF2CC", "TO BUILD": "FCE4D6", "BUILT": "F8CBAD",
    "REJECTED": "EDEDED", "NO RESPONSE": "EDEDED", "CLOSED": "EDEDED", "PARKED": "EDEDED",
    "WITHDRAWN": "EDEDED",
}


# ---------- helpers ----------

def parse_date(v):
    if v in (None, ""):
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    m = re.match(r"(\d{4}-\d{2}-\d{2})", str(v).strip())
    return dt.date.fromisoformat(m.group(1)) if m else v


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def key(company, role):
    return f"{norm(company)}|{norm(role)}"


def matches_target(company, target):
    """True if the company name starts at a word boundary in a resume target slug
    (so "Fin" does not match "Finaira", but "Mistral AI" matches "MistralAI_DS")."""
    q = norm(company).replace(" ", "")
    toks = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", str(target or ""))
    toks = [x.lower() for x in toks]
    for i in range(len(toks)):
        joined = "".join(toks[i:])
        if joined.startswith(q) and (len(joined) == len(q) or any(
                "".join(toks[i:j]) == q for j in range(i + 1, len(toks) + 1))):
            return True
    return False


def cols_for(ws):
    return [c.value for c in ws[1]]


def rows(ws):
    cols = cols_for(ws)
    out = []
    for r in ws.iter_rows(min_row=2):
        vals = [c.value for c in r]
        if not any(v not in (None, "") for v in vals):
            continue
        d = dict(zip(cols, vals))
        d["_row"] = r[0].row
        out.append(d)
    return out


def next_id(ws, col, *more):
    # Pipeline ids must stay unique across Archive too: archiving the highest ids
    # otherwise lets the next add reuse them (hit 2026-09-27, ids 266/267).
    ids = []
    for d in [d for w in (ws, *more) for d in rows(w)]:
        try:
            ids.append(int(str(d.get(col)).lstrip("R")))
        except (TypeError, ValueError):
            pass
    return max(ids, default=0) + 1


def set_cell(ws, row, colname, value):
    cols = cols_for(ws)
    if colname not in cols:
        # A column from the lists that the header row does not have yet. Stop before
        # anything is saved, so no value lands in a wrong column.
        sys.exit(f"{ws.title} has no {colname} column yet. {MIGRATE_HINT}")
    c = ws.cell(row=row, column=cols.index(colname) + 1)
    if colname in DATE_COLS:
        value = parse_date(value)
    if colname == "fit_rating" and value not in (None, ""):
        try:
            value = int(value)
        except ValueError:
            pass
    c.value = value if value != "" else None
    if colname in DATE_COLS:
        c.number_format = "yyyy-mm-dd"
    if colname in URL_COLS and isinstance(value, str) and value.startswith("http"):
        c.hyperlink = value
        c.style = "Hyperlink"
    if colname in FILE_COLS and isinstance(value, str) and value:
        c.hyperlink = str((ROOT / value).resolve()) if not Path(value).is_absolute() else value
        c.style = "Hyperlink"


def write_formulas(ws, row):
    """Formula columns that must exist on every Pipeline row."""
    cols = cols_for(ws)
    sd = get_column_letter(cols.index("sent_date") + 1)
    c = ws.cell(row=row, column=cols.index("days_since_sent") + 1)
    c.value = f'=IF({sd}{row}="","",TODAY()-{sd}{row})'
    c.number_format = "0"


def parse_kv(args):
    out = {}
    for a in args:
        if "=" not in a:
            sys.exit(f"expected field=value, got: {a}")
        k, v = a.split("=", 1)
        out[k.strip()] = v.strip()
    return out


_lock_fd = None


def lock(exclusive):
    """A lock on the sidecar file (portable.lock). Returns True when this call took the lock, False
    when this process already holds it (so a load then save never deadlocks)."""
    global _lock_fd
    if _lock_fd is not None:
        return False
    fd = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        portable.lock(fd, exclusive=exclusive)
    except BaseException:
        os.close(fd)
        raise
    _lock_fd = fd
    return True


def unlock():
    global _lock_fd
    if _lock_fd is not None:
        portable.unlock(_lock_fd)
        os.close(_lock_fd)
        _lock_fd = None


def load(write=False):
    """Read the workbook. write=True keeps an exclusive lock until save(), so two
    commands that write can never interleave and lose each other's change.
    Read-only callers hold a shared lock only while the file is read."""
    if not XLSX.exists():
        sys.exit(f"{XLSX} not found")
    took = lock(exclusive=write)
    try:
        wb = load_workbook(XLSX)
    except BaseException:
        if took:
            unlock()
        raise
    if took and not write:
        unlock()
    return wb


def save(wb):
    """Atomic save: write a temp file in the same folder, then rename it over the
    workbook. The temp file never outlives the call. Releases the write lock. On Windows a workbook
    open in Excel cannot be replaced, so after about two seconds of tries it stops with one line."""
    fd, tmp = tempfile.mkstemp(dir=XLSX.parent, prefix=f".{XLSX.name}.", suffix=".tmp")
    os.close(fd)
    try:
        wb.save(tmp)
        try:
            os.chmod(tmp, stat.S_IMODE(XLSX.stat().st_mode))
        except OSError:
            pass
        try:
            portable.replace(tmp, XLSX)
        except portable.Busy:
            sys.exit("Close the tracker in Excel, then try again.")
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    finally:
        unlock()


def copy_row(ws, row, src):
    """Write a Pipeline-shaped record into ws at row (Pipeline <-> Archive moves)."""
    for k in PIPELINE_COLS:
        if k != "days_since_sent" and src.get(k) not in (None, ""):
            set_cell(ws, row, k, src[k])


def find_by_id(wb, rid):
    """(sheet, record) for a Pipeline or Archive id, else (None, None)."""
    for name in ("Pipeline", "Archive"):
        hit = next((d for d in rows(wb[name]) if str(d.get("id")) == str(rid)), None)
        if hit:
            return wb[name], hit
    return None, None


def warn_enums(kv, skip=()):
    for k, allowed in ENUMS.items():
        v = kv.get(k)
        if k not in skip and v not in (None, "") and v not in allowed:
            print(f"warning: {k}={v} is not in the list ({', '.join(allowed)}). Written anyway.",
                  file=sys.stderr)


def one_line(v, limit=None):
    s = " ".join(str(v if v is not None else "").split())
    if limit and len(s) > limit:
        s = s[:limit - 3].rstrip() + "..."
    return s


def stop(msg):
    """Give the write lock back, then end with one line and nothing saved."""
    unlock()
    sys.exit(msg)


def parse_rounds(v):
    """The rounds of a cell as a list of {at, said, by}, oldest first, by kept as written. A round from before
    by was written has {at, said} alone and still reads. A blank cell has none. A cell that holds anything else
    raises ValueError, so no write builds on it."""
    if v in (None, ""):
        return []
    try:
        data = json.loads(v) if isinstance(v, str) else None
    except ValueError:
        data = None
    if not isinstance(data, list) or not all(
            isinstance(r, dict) and set(r) in (set(ROUND_KEYS), set(ROUND_KEYS) | {"by"})
            and isinstance(r["at"], str) and is_day(r["at"]) and isinstance(r["said"], str)
            and len(r["said"]) <= WORDS_MAX and r.get("by", "you") in ROUND_BY for r in data):
        raise ValueError('rounds is a JSON list of {"at": "YYYY-MM-DD", "said": "<words>", "by": "record" or "you"}')
    return data


def rounds_text(rounds):
    return json.dumps(rounds, ensure_ascii=False)


def check_values(kv):
    """Refuse a send_mode off SEND_MODES or a rounds cell that is not a list of rounds, before anything loads."""
    if kv.get("send_mode") not in (None, "") and kv["send_mode"] not in SEND_MODES:
        sys.exit(f"send_mode is one of {', '.join(SEND_MODES)}, not {one_line(kv['send_mode'], 20)}")
    if "rounds" in kv:
        try:
            parse_rounds(kv["rounds"])
        except ValueError as e:
            sys.exit(str(e))
        if len(kv["rounds"]) > CELL_MAX:
            sys.exit("rounds is too long for one cell")


def stage_phrase(status):
    s = str(status or "").strip().upper()
    return STATUS_PHRASES.get(s, f"is at {one_line(s, 30).lower() or 'no status'}")


def outcome_problem(company, status, what, radar=False):
    """Why What happened cannot move this row, in one plain line with no final period, or None. status is the
    Pipeline status, and radar is True for an open Radar row, which he applied to himself."""
    if what not in OUTCOMES:
        return f"{one_line(what, 20)} is not one of {', '.join(OUTCOMES)}"
    name = one_line(company, 80) or "This role"
    to, starts, label = OUTCOMES[what]
    if radar:
        return None if what != "ANSWERED" else f"{name} has no reply to answer, so nothing changed"
    s = str(status or "").strip().upper()
    if to and s == to and what != "NEXT":
        return f"{name} {stage_phrase(s)} already, so nothing changed"
    if s not in starts:
        if what == "ANSWERED":
            return f"{name} {stage_phrase(s)}, so there is no reply to answer and nothing changed"
        return f"{name} {stage_phrase(s)}, so {label} does not fit it and nothing changed"
    return None


def migrate_wb(wb):
    """Add any header cell of the column lists that Pipeline, Archive or Radar lacks, at the end of its
    header row, in list order. Existing columns never move. Returns one line per sheet that changed."""
    added = []
    for name, cols in (("Pipeline", PIPELINE_COLS), ("Archive", PIPELINE_COLS), ("Radar", RADAR_COLS)):
        ws = wb[name]
        have = cols_for(ws)
        missing = [c for c in cols if c not in have]
        last = max((i for i, v in enumerate(have, 1) if v not in (None, "")), default=0)
        for i, c in enumerate(missing, last + 1):
            ws.cell(row=1, column=i, value=c)
        if missing:
            added.append(f"{name}: added {', '.join(missing)}")
    return added


def radar_row(wb, rid):
    return next((d for d in rows(wb["Radar"]) if d.get("radar_id") == rid), None)


def open_radar(wb, rid):
    """The open Radar row of rid, or stop with one line: a row that is gone, decided or promoted."""
    src = radar_row(wb, rid)
    if not src:
        stop(f"no Radar row {rid}")
    if src.get("pipeline_id"):
        stop(f"{rid} already promoted to Pipeline id {src['pipeline_id']}")
    if src.get("decision"):
        stop(f"{rid} already has the decision {src['decision']}")
    return src


def promote_row(wb, src):
    """Write the Radar row src to Pipeline as SCOUTED and mark it promoted. Returns the new Pipeline id."""
    radar, pipe = wb["Radar"], wb["Pipeline"]
    row = pipe.max_row + 1
    new_id = next_id(pipe, "id", wb["Archive"])
    mapped = {
        "id": new_id, "date_added": dt.date.today().isoformat(), "company": src.get("company"),
        "role": src.get("role"), "lane": src.get("lane"), "geo": src.get("location"),
        "cv_preset": src.get("cv_preset"), "found_via": src.get("found_via"),
        "posting_url": src.get("posting_url"), "posted_date": src.get("posted_date"),
        "deadline": src.get("deadline"), "status": "SCOUTED",
        "last_update": dt.date.today().isoformat(),
        "notes": " ".join(x for x in (src.get("why_it_fits"), f"Flags: {src['flags']}" if src.get("flags") else "") if x),
        "send_mode": src.get("send_mode"),  # his flip on the Radar row goes with it
    }
    for k, v in mapped.items():
        if v not in (None, ""):
            set_cell(pipe, row, k, v)
    write_formulas(pipe, row)
    set_cell(radar, src["_row"], "decision", "Promote")
    set_cell(radar, src["_row"], "pipeline_id", new_id)
    return new_id


def write_update(wb, ws, target, kv):
    """The update rules on one Pipeline or Archive row, in the loaded workbook: status in capitals, last_update
    today unless given, SENT dating, follow_up_due, and an Archive row set to REPLIED, INTERVIEW or OFFER
    moved back to Pipeline. Returns True when it moved. The caller formats and saves."""
    for k in kv:
        if k not in cols_for(ws):
            stop(f"{ws.title} has no {k} column yet. {MIGRATE_HINT}")
    if "status" in kv:
        kv["status"] = kv["status"].upper()
    warn_enums(kv)  # a value outside its list is written anyway, with a warning on stderr
    today = dt.date.today().isoformat()
    kv.setdefault("last_update", today)
    # SENT dating: only when this call sets status=SENT. The date stated in the call
    # wins. Else a row with no sent_date gets today, marked approximate in notes.
    if kv.get("status") == "SENT" and "sent_date" not in kv and not target.get("sent_date"):
        kv["sent_date"] = today
        base = kv["notes"] if "notes" in kv else target.get("notes")
        kv["notes"] = " | ".join(x for x in (str(base or "").strip(),
                                             f"sent_date approximate (set by tracker.py on {today})") if x)
    if kv.get("sent_date") and not kv.get("follow_up_due") and not target.get("follow_up_due"):
        kv["follow_up_due"] = (parse_date(kv["sent_date"]) + dt.timedelta(days=FOLLOW_UP_DAYS)).isoformat()
    for k, v in kv.items():
        set_cell(ws, target["_row"], k, v)
    moved = ws.title == "Archive" and kv.get("status") in REOPEN_STATUSES
    if moved:
        # A reply on an archived row: the whole row goes back to Pipeline.
        pipe = wb["Pipeline"]
        src = next(d for d in rows(ws) if d["_row"] == target["_row"])
        row = pipe.max_row + 1
        copy_row(pipe, row, src)
        write_formulas(pipe, row)
        rewrite_sheet(ws, [d for d in rows(ws) if d["_row"] != target["_row"]])
    return moved


def with_note(target, line):
    """The row's notes with one dated line added, or stop when the cell would be too long."""
    notes = " | ".join(x for x in (str(target.get("notes") or "").strip(), line) if x)
    if len(notes) > CELL_MAX:
        stop(f"The notes of {one_line(target.get('company'), 80)} are too long for one cell, so nothing changed.")
    return notes


def booked_round(target, day):
    """The round on record of a room, from its next_action, dated by its last_update as the row stands before this
    write (the press day when it has none), by record. None when next_action is empty or the line I sent my answer writes."""
    said = str(target.get("next_action") or "").strip()
    if not said or said == ANSWERED_NEXT:
        return None
    last = parse_date(target.get("last_update"))
    return {"at": last.isoformat() if isinstance(last, dt.date) else day, "said": said[:WORDS_MAX], "by": "record"}


def with_round(target, day, said, room=False):
    """The row's rounds with one more in his words, by you, as a cell, or stop when the cell would be too long or
    does not read. A room (room=True: INTERVIEW or OFFER before this write) whose cell is empty gets its round on
    record first, so that round keeps its own day once the write moves last_update to today."""
    try:
        rounds = parse_rounds(target.get("rounds"))
    except ValueError as e:
        stop(f"The rounds of {one_line(target.get('company'), 80)} do not read, so nothing changed. {e}")
    booked = booked_round(target, day) if room and not rounds else None
    text = rounds_text(([booked] if booked else []) + rounds + [{"at": day, "said": said, "by": "you"}])
    if len(text) > CELL_MAX:
        stop(f"The rounds of {one_line(target.get('company'), 80)} are too long for one cell, so nothing changed.")
    return text


def kept_round(target, day):
    """The rounds cell of a room a write leaves without a new round: its round on record carried into an empty cell, so
    it keeps its own day once the write moves last_update. None leaves the cell as it is."""
    try:
        if parse_rounds(target.get("rounds")):
            return None
    except ValueError:
        return None
    booked = booked_round(target, day)
    return rounds_text([booked]) if booked else None


def day_arg(kv):
    """The day= of a call, checked, or today."""
    day = kv.pop("day", "") or dt.date.today().isoformat()
    if not is_day(day):
        sys.exit("day is a date such as 2026-11-04")
    return day


def words_arg(kv):
    """The words= of a call: his words from the page, ends trimmed, inner lines kept, at most WORDS_MAX."""
    words = str(kv.pop("words", "") or "").strip()
    if len(words) > WORDS_MAX:
        sys.exit(f"words is at most {WORDS_MAX} characters")
    return words


def host_of(url):
    u = str(url or "").strip()
    if not u or u.lower().startswith("mailto:"):
        return ""
    if "://" not in u:
        u = "https://" + u
    h = (urlsplit(u).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


LINKEDIN_VIEW = re.compile(r"/jobs/view/(?:[^/]*-)?(\d+)(?:/|$)")
# A Workday job path: an optional locale (/en-US/), the site, /job/ or /details/, any location segments,
# the title slug ending in _<job id>, and an optional /apply with what follows it.
WORKDAY_JOB = re.compile(r"/(?:[a-z]{2}-[a-z]{2}/)?([^/]+)/(?:job|details)/(?:[^/]+/)*?[^/]*_([^/_]+)(?:/apply(?:/.*)?)?/?", re.I)
# Query keys that name the job itself (Greenhouse gh_jid, Bain and Flix jobid, Avature
# jobId, UltiPro opportunityId, Dalux hr, Amazon base_query). normalise_url drops the
# whole query. same_job only uses these keys to refuse a match when both URLs carry one
# with different values, so a URL that gains a key (?gh_jid=...) still matches.
JOB_QUERY_KEYS = {"gh_jid", "jobid", "job_id", "jid", "id", "opportunityid", "token", "hr",
                  "base_query", "req", "reqid", "requisitionid", "postingid", "vacancyid"}


def normalise_url(url):
    """Comparable form of a posting or apply URL: lowercase host without www, no
    scheme, query, fragment or trailing slash. Every LinkedIn job URL form
    (/jobs/view/<id>, /jobs/view/<slug>-<id>, any ?currentJobId=<id>) becomes linkedin:<id>.
    A Workday job becomes host/site/job id in lower case, so the link LinkedIn hands out
    (/en-US/, no location) and the one a board sweep reads are the same job."""
    u = str(url or "").strip()
    if not u:
        return ""
    if u.lower().startswith("mailto:"):
        return "mailto:" + u[7:].split("?")[0].strip().lower()
    if "://" not in u:
        u = "https://" + u
    p = urlsplit(u)
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    query = parse_qsl(p.query, keep_blank_values=False)
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        m = LINKEDIN_VIEW.search(p.path)
        if m:
            return f"linkedin:{m.group(1)}"
        for k, v in query:
            if k.lower() == "currentjobid" and v.strip().isdigit():
                return f"linkedin:{v.strip()}"
    if host.endswith(".myworkdayjobs.com"):
        m = WORKDAY_JOB.fullmatch(p.path)
        if m:
            return f"{host}/{m.group(1).lower()}/{m.group(2).lower()}"
    return host + p.path.rstrip("/")


def job_keys(url):
    """The JOB_QUERY_KEYS a URL carries, as {key: value}, both lowercase."""
    u = str(url or "").strip()
    if "://" not in u:
        u = "https://" + u
    return {k.lower(): v.strip().lower() for k, v in parse_qsl(urlsplit(u).query)
            if k.lower() in JOB_QUERY_KEYS}


def same_job(a, b):
    """True when two URLs normalise alike and no job key differs between them
    (two Flix links with different ?jobid= are two jobs, not one)."""
    na = normalise_url(a)
    if not na or na != normalise_url(b):
        return False
    if na.startswith(("linkedin:", "mailto:")):
        return True
    ka, kb = job_keys(a), job_keys(b)
    return all(ka[k] == kb[k] for k in ka.keys() & kb.keys())


def rewrite_sheet(ws, records):
    """Clear all data rows and write records back. Used instead of delete_rows,
    which leaves hyperlinks behind at their old coordinates."""
    ws.delete_rows(2, ws.max_row)
    ws._hyperlinks = []
    for i, d in enumerate(records, 2):
        for k, v in d.items():
            if k != "_row" and k != "days_since_sent" and v not in (None, ""):
                set_cell(ws, i, k, v)


def wrap_body_cells(ws, colname):
    """Wrap long text so it stays readable when the column is narrow."""
    cols = cols_for(ws)
    if colname not in cols:
        return
    idx = cols.index(colname) + 1
    for r in range(2, ws.max_row + 1):
        ws.cell(row=r, column=idx).alignment = Alignment(wrap_text=True, vertical="top")


# ---------- formatting ----------

def style_sheet(ws, validations):
    cols = cols_for(ws)
    for i, name in enumerate(cols, 1):
        h = ws.cell(row=1, column=i)
        h.fill, h.font = HEADER_FILL, HEADER_FONT
        h.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS.get(name, 14)
    ws.freeze_panes = "E2" if ws.title in ("Pipeline", "Radar") else "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{max(ws.max_row, 2)}"
    ws.row_dimensions[1].height = 30
    for name in ("gap_named", "notes", "next_action", "why_it_fits", "detail", "role", "rounds"):
        wrap_body_cells(ws, name)
    ws.data_validations.dataValidation = []
    for colname, listname in validations.items():
        if colname not in cols:
            continue
        L = get_column_letter(cols.index(colname) + 1)
        dv = DataValidation(type="list", formula1=f"={listname}", allow_blank=True)
        dv.add(f"{L}2:{L}2000")
        ws.add_data_validation(dv)


def status_colors(ws):
    cols = cols_for(ws)
    if "status" not in cols:
        return
    S = get_column_letter(cols.index("status") + 1)
    last = get_column_letter(len(cols))
    ws.conditional_formatting = type(ws.conditional_formatting)()
    rng = f"A2:{last}2000"
    if "follow_up_due" in cols:
        F = get_column_letter(cols.index("follow_up_due") + 1)
        ws.conditional_formatting.add(
            f"{F}2:{F}2000",
            FormulaRule(formula=[f'AND(${S}2="SENT",${F}2<>"",${F}2<=TODAY())'],
                        fill=PatternFill("solid", fgColor="FF9999"), font=Font(bold=True)))
    for st, color in STATUS_COLORS.items():
        ws.conditional_formatting.add(
            rng, FormulaRule(formula=[f'${S}2="{st}"'], fill=PatternFill("solid", fgColor=color)))


def fit_colors(ws):
    cols = cols_for(ws)
    F = get_column_letter(cols.index("fit") + 1)
    ws.conditional_formatting = type(ws.conditional_formatting)()
    for val, color in (("High", "C6EFCE"), ("Medium", "FFF2CC"), ("Low", "EDEDED")):
        ws.conditional_formatting.add(
            f"{F}2:{F}2000", FormulaRule(formula=[f'{F}2="{val}"'], fill=PatternFill("solid", fgColor=color)))


def build_dashboard(wb):
    ws = wb["Dashboard"]
    ws.delete_rows(1, ws.max_row)
    p = wb["Pipeline"]
    pc = cols_for(p)
    S = f"Pipeline!${get_column_letter(pc.index('status') + 1)}:${get_column_letter(pc.index('status') + 1)}"
    F = f"Pipeline!${get_column_letter(pc.index('follow_up_due') + 1)}:${get_column_letter(pc.index('follow_up_due') + 1)}"
    LN = f"Pipeline!${get_column_letter(pc.index('lane') + 1)}:${get_column_letter(pc.index('lane') + 1)}"
    rc = cols_for(wb["Radar"])
    RD = f"Radar!${get_column_letter(rc.index('decision') + 1)}:${get_column_letter(rc.index('decision') + 1)}"
    RF = f"Radar!${get_column_letter(rc.index('fit') + 1)}:${get_column_letter(rc.index('fit') + 1)}"

    ws["A1"] = "Job Search Dashboard"
    ws["A1"].font = Font(bold=True, size=16)
    ws["A2"] = "Counts recalculate when the file is opened in Excel. Source: Pipeline and Radar sheets."
    ws["A2"].font = Font(italic=True, color="666666")

    ws["A4"], ws["B4"] = "Pipeline by status", "count"
    r = 5
    for st in STATUSES:
        ws.cell(row=r, column=1, value=st)
        ws.cell(row=r, column=2, value=f'=COUNTIF({S},"{st}")')
        r += 1
    ws.cell(row=r, column=1, value="Total roles in Pipeline").font = Font(bold=True)
    ws.cell(row=r, column=2, value=f"=SUM(B5:B{r - 1})").font = Font(bold=True)

    ws["D4"], ws["E4"] = "Action needed", "count"
    ws["D5"], ws["E5"] = "Follow-ups due (SENT, due today or earlier)", f'=COUNTIFS({S},"SENT",{F},"<="&TODAY())'
    ws["D6"], ws["E6"] = "SCOUTED, waiting for your go / pass", f'=COUNTIF({S},"SCOUTED")'
    ws["D7"], ws["E7"] = "TO BUILD", f'=COUNTIF({S},"TO BUILD")'
    ws["D8"], ws["E8"] = "BUILT but not sent", f'=COUNTIF({S},"BUILT")'
    ws["D9"], ws["E9"] = "Radar: High fit, undecided", f'=COUNTIFS({RF},"High",{RD},"")'
    ws["D10"], ws["E10"] = "Radar: Medium fit, undecided", f'=COUNTIFS({RF},"Medium",{RD},"")'

    ws["D12"], ws["E12"] = "Pipeline by lane", "count"
    for i, ln in enumerate(LANES):
        ws.cell(row=13 + i, column=4, value=ln)
        ws.cell(row=13 + i, column=5, value=f'=COUNTIF({LN},"{ln}")')
    ws.cell(row=16, column=4, value="Lane not set yet")
    ws.cell(row=16, column=5, value=f'=COUNTA(Pipeline!$A:$A)-1-SUM(E13:E15)')

    ws["D18"], ws["E18"] = "Conversion", "value"
    ws["D19"], ws["E19"] = "Applications sent (SENT and beyond)", \
        f'=SUM(COUNTIF({S},{{"SENT","REPLIED","INTERVIEW","OFFER","HIRED","REJECTED","NO RESPONSE"}}))'
    ws["D20"], ws["E20"] = "Got a human response (REPLIED / INTERVIEW / OFFER / HIRED)", \
        f'=SUM(COUNTIF({S},{{"REPLIED","INTERVIEW","OFFER","HIRED"}}))'
    ws["D21"], ws["E21"] = "Response rate", '=IF(E19=0,"",E20/E19)'
    ws["E21"].number_format = "0%"

    # Ready-to-submit list: every BUILT row with clickable apply link and files.
    r0 = 25
    ws.cell(row=r0, column=1, value="READY TO SUBMIT: click Apply, attach the CV and cover letter, then tell Claude the date").font = Font(bold=True, size=13)
    heads = ["id", "company", "role", "apply link", "CV", "cover letter / email", "how to apply", "messages"]
    for i, h in enumerate(heads, 1):
        c = ws.cell(row=r0 + 1, column=i, value=h)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    r = r0 + 2
    for d in rows(p):
        if str(d.get("status")).upper() != "BUILT":
            continue
        ws.cell(row=r, column=1, value=d.get("id"))
        ws.cell(row=r, column=2, value=d.get("company"))
        ws.cell(row=r, column=3, value=d.get("role"))
        for col, key, label in ((4, "posting_url", "Apply"), (5, "cv_file", "CV"), (6, "cover_letter_file", "Letter")):
            v = d.get(key)
            if v:
                c = ws.cell(row=r, column=col, value=label)
                c.hyperlink = v if str(v).startswith(("http", "mailto:", "/")) else str((ROOT / v).resolve())
                c.style = "Hyperlink"
        ws.cell(row=r, column=7, value=d.get("channel") or "")
        if d.get("outreach_file"):
            c = ws.cell(row=r, column=8, value="Messages")
            c.hyperlink = str((ROOT / d["outreach_file"]).resolve())
            c.style = "Hyperlink"
        r += 1
    if r == r0 + 2:
        ws.cell(row=r, column=1, value="Nothing built and waiting. Pick Radar rows to build.")

    for c in ("A4", "B4", "D4", "E4", "D12", "E12", "D18", "E18"):
        ws[c].fill, ws[c].font = HEADER_FILL, HEADER_FONT
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 8
    ws.column_dimensions["C"].width = 4
    ws.column_dimensions["D"].width = 52
    ws.column_dimensions["E"].width = 10
    ws.column_dimensions["F"].width = 18
    ws.column_dimensions["G"].width = 40


def build_lists(wb, presets=None):
    """The hidden Lists sheet and its named ranges, the dropdowns' values. presets defaults to PRESETS."""
    ws = wb["Lists"]
    ws.delete_rows(1, ws.max_row)
    from openpyxl.workbook.defined_name import DefinedName
    for i, (name, values) in enumerate(
            [("L_status", STATUSES), ("L_lane", LANES), ("L_verdict", VERDICTS),
             ("L_fit", FITS), ("L_decision", DECISIONS[1:]), ("L_preset", presets or PRESETS)], 1):
        ws.cell(row=1, column=i, value=name)
        for j, v in enumerate(values, 2):
            ws.cell(row=j, column=i, value=v)
        L = get_column_letter(i)
        ref = f"Lists!${L}$2:${L}${len(values) + 1}"
        if name in wb.defined_names:
            del wb.defined_names[name]
        wb.defined_names[name] = DefinedName(name, attr_text=ref)
    ws.sheet_state = "hidden"


def format_all(wb):
    build_lists(wb)
    style_sheet(wb["Pipeline"], {"status": "L_status", "lane": "L_lane",
                                 "verdict": "L_verdict", "cv_preset": "L_preset"})
    style_sheet(wb["Archive"], {"status": "L_status", "lane": "L_lane", "verdict": "L_verdict"})
    style_sheet(wb["Radar"], {"fit": "L_fit", "lane": "L_lane", "decision": "L_decision",
                              "cv_preset": "L_preset"})
    style_sheet(wb["Protocol"], {})
    if "History" in wb.sheetnames:
        style_sheet(wb["History"], {})
    for name in ("Pipeline", "Archive"):
        status_colors(wb[name])
        for d in rows(wb[name]):
            write_formulas(wb[name], d["_row"])
    fit_colors(wb["Radar"])
    build_dashboard(wb)
    wb.active = wb.sheetnames.index("Dashboard")


# ---------- commands ----------

def cmd_list(args):
    sheet, status = "Pipeline", None
    if "--sheet" in args:
        sheet = args[args.index("--sheet") + 1]
    if "--status" in args:
        status = args[args.index("--status") + 1].upper()
    wb = load()
    for d in rows(wb[sheet]):
        if status and str(d.get("status") or "").upper() != status:
            continue
        rid = d.get("id") or d.get("radar_id")
        print(f"{rid} | {d.get('status') or d.get('fit') or ''} | {d.get('company')} | "
              f"{d.get('role')} | {d.get('geo') or d.get('location') or ''}")


def cmd_find(args):
    q_company = norm(args[0])
    q_role = norm(args[1]) if len(args) > 1 else ""
    wb = load()
    for sheet in ("Pipeline", "Radar", "Archive"):
        for d in rows(wb[sheet]):
            if q_company in norm(d.get("company")) and q_role in norm(d.get("role")):
                clean = {k: (parse_date(v).isoformat() if isinstance(v, (dt.date, dt.datetime)) else v)
                         for k, v in d.items() if v not in (None, "") and k != "_row"}
                print(f"[{sheet}] {clean}")
    if "History" in wb.sheetnames:
        for d in rows(wb["History"]):
            if q_company and matches_target(q_company, d.get("target")):
                print(f"[History] {parse_date(d.get('file_date'))} | {d.get('target')} | {d.get('path')}")


def all_keys(wb):
    ks = set()
    for sheet in ("Pipeline", "Radar", "Archive"):
        for d in rows(wb[sheet]):
            if d.get("company") and d.get("role"):
                ks.add(key(d["company"], d["role"]))
    return ks


def cmd_exists(args):
    if len(args) == 1:
        return exists_url(args[0])
    if len(args) < 2:
        sys.exit("exists needs <company> <role> or one URL")
    wb = load()
    sys.exit(0 if key(args[0], args[1]) in all_keys(wb) else 1)


def exists_url(url):
    """exists <url>: match posting_url and apply_url across Pipeline, Radar and Archive."""
    want = normalise_url(url)
    if not want:
        sys.exit(1)
    wb = load()
    hits = []
    for sheet, idcol in (("Pipeline", "id"), ("Radar", "radar_id"), ("Archive", "id")):
        for d in rows(wb[sheet]):
            if any(d.get(c) and same_job(url, d[c]) for c in ("posting_url", "apply_url")):
                hits.append(f"{d.get(idcol)} {sheet} {d.get('company')} | {d.get('role')}")
    if not hits:
        print(f"not tracked: {want}", file=sys.stderr)
        sys.exit(1)
    print("\n".join(hits))
    sys.exit(0)


def show_value(k, v, d):
    if k == "days_since_sent":
        sd = parse_date(d.get("sent_date"))
        return (dt.date.today() - sd).days if isinstance(sd, dt.date) else None
    if isinstance(v, (dt.date, dt.datetime)):
        return parse_date(v).isoformat()
    if isinstance(v, str) and v.startswith("="):
        return None  # a formula, not a value
    return one_line(v)


def cmd_show(args):
    if not args:
        sys.exit("show needs an id, for example 584 or R12")
    q = args[0].strip().upper()
    sheets = (("Radar", "radar_id"),) if q.startswith("R") else (("Pipeline", "id"), ("Archive", "id"))
    wb = load()
    for sheet, idcol in sheets:
        d = next((d for d in rows(wb[sheet]) if str(d.get(idcol)).strip().upper() == q), None)
        if d:
            print(f"[{sheet}]")
            for k in cols_for(wb[sheet]):
                v = show_value(k, d.get(k), d) if k else None
                if v not in (None, ""):
                    print(f"{k}: {v}")
            return
    print(f"no row with id {args[0]}", file=sys.stderr)
    sys.exit(1)


def queue_rows(wb, via=""):
    """(ready, parked, no_url): the BUILT rows on Pipeline. ready have an apply_url and are not parked,
    parked wait on him (next_action YOURS:) or are his to send (send_mode in HIS_SEND, his flip How it goes in),
    no_url have no link yet or are held until he answers the card on the built rows (map_work.held). via keeps
    only the rows whose found_via holds the text. The one rule of what can be submitted: cmd_queue and the
    control page read it."""
    from map_work import held, hold_via
    hold = hold_via()
    ready, parked, no_url = [], [], []
    for d in rows(wb["Pipeline"]):
        if str(d.get("status") or "").upper() != "BUILT":
            continue
        if via and via not in str(d.get("found_via") or "").lower():
            continue
        if str(d.get("next_action") or "").strip().upper().startswith("YOURS:"):
            parked.append(d)
        elif held(d, hold):
            no_url.append(d)
        elif str(d.get("send_mode") or "").strip().lower() in HIS_SEND:
            parked.append(d)  # he said he sends this one himself
        else:
            ready.append(d)
    return ready, parked, no_url


def cmd_queue(args):
    """BUILT rows that have an apply_url and are not parked (next_action YOURS:, or send_mode you or email),
    optionally only those whose found_via holds the text. BUILT rows with no apply_url are counted at the end."""
    via = " ".join(args).strip().lower()
    wb = load()
    if "apply_url" not in cols_for(wb["Pipeline"]):
        sys.exit(f"Pipeline has no apply_url column yet. {MIGRATE_HINT}")
    ready, parked, no_url = queue_rows(wb, via)
    for d in ready:
        print(" | ".join(one_line(x) for x in (d.get("id"), d.get("company"), d.get("role"),
                                                d.get("ats"), d.get("apply_url")))
              + " | " + one_line(d.get("next_action"), 80))
    if not ready:
        print("nothing queued", file=sys.stderr)
    yours_ = [d for d in parked if str(d.get("next_action") or "").strip().upper().startswith("YOURS:")]
    his = [d for d in parked if d not in yours_]
    if yours_:
        print(f"{len(yours_)} parked rows left out, see: python3 scripts/tracker.py yours", file=sys.stderr)
    if his:
        print(f"{len(his)} rows he sends himself left out (send_mode you or email): "
              f"{', '.join(str(d.get('id')) for d in his)}", file=sys.stderr)
    if no_url:
        print(f"{len(no_url)} BUILT rows have no apply_url or wait on his answer about built roles: {', '.join(str(d.get('id')) for d in no_url)}", file=sys.stderr)


def tenant_of(d):
    if d.get("ats"):
        return one_line(d["ats"])
    return host_of(d.get("apply_url")) or host_of(d.get("posting_url")) or "(no link)"


def yours(wb):
    """[(tenant, rows)]: rows whose next_action starts with YOURS:, grouped by tenant (ats, else the link's
    host), the biggest group first. cmd_yours prints them and the checks of the control page read them."""
    groups = {}
    for sheet in ("Pipeline", "Archive"):
        for d in rows(wb[sheet]):
            if str(d.get("next_action") or "").strip().upper().startswith("YOURS:"):
                groups.setdefault(tenant_of(d), []).append(d)
    return [(t, groups[t]) for t in sorted(groups, key=lambda t: (-len(groups[t]), t.lower()))]


def cmd_yours(_):
    """Rows whose next_action starts with YOURS:, grouped by tenant (ats, else the link's host)."""
    groups = yours(load())
    if not groups:
        print("nothing marked YOURS:")
        return
    for t, ds in groups:
        print(f"{t} ({len(ds)})")
        for d in ds:
            print(f"  {d.get('id')} | {d.get('company')} | {d.get('role')} | {one_line(d.get('next_action'))}")


def outcome_of(d):
    """(sent, positive, rejected) of one row: the one definition behind count and outcomes."""
    st = str(d.get("status") or "").strip().upper()
    return d.get("sent_date") not in (None, ""), st in POSITIVE_REPLIES, st == "REJECTED"


def print_counts(title, rows_):
    """One table of [name, sends, positive, rejected] rows and its total."""
    w = min(48, max([len(title)] + [len(r[0]) for r in rows_]))
    print(f"{title:<{w}}  {'sends':>5}  {'positive':>8}  {'rejected':>8}")
    tot = [0, 0, 0]
    for k, s, p, r in rows_:
        tot = [tot[0] + s, tot[1] + p, tot[2] + r]
        print(f"{one_line(k, w):<{w}}  {s:>5}  {p:>8}  {r:>8}")
    print(f"{'total':<{w}}  {tot[0]:>5}  {tot[1]:>8}  {tot[2]:>8}")


def cmd_count(_):
    """Sends and replies over Pipeline and Archive, by sent_date month and by found_via."""
    wb = load()
    by_month, by_via = {}, {}
    sent_no_date = approx = 0
    for d in rows(wb["Pipeline"]) + rows(wb["Archive"]):
        raw = d.get("sent_date")
        sent, pos, rej = outcome_of(d)
        if str(d.get("status") or "").strip().upper() == "SENT" and not sent:
            sent_no_date += 1
        if not (sent or pos or rej):
            continue
        sd = parse_date(raw)
        month = sd.strftime("%Y-%m") if isinstance(sd, dt.date) else (str(raw) if sent else "no sent_date")
        via = one_line(d.get("found_via")) or "(blank)"
        for table, k in ((by_month, month), (by_via, via)):
            c = table.setdefault(k, [0, 0, 0])
            c[0] += sent
            c[1] += pos
            c[2] += rej
        if sent and "sent_date approximate" in str(d.get("notes") or ""):
            approx += 1

    print_counts("month", [[k, *by_month[k]] for k in sorted(by_month, key=lambda k: (k == "no sent_date", k))])
    print()
    print_counts("found_via", [[k, *by_via[k]] for k in sorted(by_via, key=lambda k: (-by_via[k][0], k.lower()))])
    print()
    print(f"SENT rows with no sent_date: {sent_no_date}")
    print(f"Counted sends marked sent_date approximate: {approx}")
    print(COUNT_LEGEND)
    print("Replies count only what was pasted into the tracker.")


def lane_name(v):
    """Lane 1 for 1, 1.0, lane 1 or LANE1. Only that obvious spelling is merged, any other text stays as written."""
    s = one_line(v)
    m = re.fullmatch(r"(?:lane\s*)?([1-9])(?:\.0)?", s, re.I)
    return f"Lane {m.group(1)}" if m else s


def route_name(v):
    """The route of a free-text channel cell, so no address or one-off name reaches the page. Blank stays blank."""
    v = one_line(v)
    return next((name for name, word in ROUTES if word in v.lower()), "Company site or form") if v else ""


def link_in(cell):
    """The web address a link cell opens with, or an empty string. Words such as "LinkedIn post, Malek Ziad" and a
    mail address are no link. A note after a real address stays out of it, and a bare site address counts."""
    import ats
    url = ats.norm_url(" ".join(one_line(cell).split()[:1]))
    u = ats.split(url)
    shaped = "@" not in u.netloc and re.fullmatch(r"[\w-]+(?:\.[\w-]+)+", u.hostname or "")
    return url if shaped and not ats.bad_url(url) else ""


def tier_of(d):
    """A row's ATS tier. The ats column first, since ats.py tier wrote it after following redirects, and a name not in
    ats.HOST_RULES falls through. Then an ATS name as a whole word in the channel cell, which says where he applied.
    Then the apply or posting url by ats.classify, on the url alone: no network and no redirect, so a career site that
    hides its ATS and has no name in either cell shows as unknown. A LinkedIn listing says where he found the role and
    not which ATS took the application, so LinkedIn is no name, its posting link is unknown, and only its apply link is amber."""
    import ats
    names = {name: tier for _, tier, name in ats.HOST_RULES if name != ats.LINKEDIN}
    in_channel = re.search(r"\b(?:" + "|".join(names) + r")\b", one_line(d.get("channel")), re.I)
    named = names.get(one_line(d.get("ats")).lower()) or (in_channel and names[in_channel.group().lower()])
    apply_link = link_in(d.get("apply_url"))
    url = apply_link or link_in(d.get("posting_url"))
    if named or not url:
        return named or NO_LINK
    tier, name, _ = ats.classify(url)
    return "unknown" if name == "unknown" or (name == ats.LINKEDIN and not apply_link) else tier


def outcome_tables(wb=None):
    """Sends, positive and rejected by lane, CV preset, ATS tier and route, over the rows of Pipeline and Archive.
    {"tables": [{"title", "note" (some), "rows": [[name, sends, positive, rejected]]}], "total": [sends, positive, rejected],
    "note"}. Counts only, by name and never by count, and it orders or gates nothing. It reads and never saves."""
    wb = load() if wb is None else wb
    lanes, presets, routes = {}, {}, {}
    tiers = {t: [0, 0, 0] for t in (*TIERS, "unknown", NO_LINK)}
    total = [0, 0, 0]
    for d in rows(wb["Pipeline"]) + rows(wb["Archive"]):
        got = outcome_of(d)
        if not any(got):
            continue
        total = [a + b for a, b in zip(total, got)]
        for table, k in ((lanes, lane_name(d.get("lane"))), (presets, one_line(d.get("cv_preset"))),
                         (routes, route_name(d.get("channel"))), (tiers, tier_of(d))):  # channel is blank on most rows
            k = k or NOT_RECORDED
            table[k] = [a + b for a, b in zip(table.get(k, [0, 0, 0]), got)]

    def named(table):
        return [[one_line(k, 60), *table[k]] for k in sorted(table, key=lambda k: (k == NOT_RECORDED, k.lower()))]

    return {"tables": [{"title": "Lane", "rows": named(lanes)}, {"title": "CV preset", "rows": named(presets)},
                       {"title": "ATS tier", "note": TIER_NOTE, "rows": [[k, *c] for k, c in tiers.items()]},
                       {"title": "Route", "rows": named(routes)}],
            "total": total, "note": OUTCOME_NOTE}


def cmd_outcomes(_):
    """The tables of outcome_tables, for a session to read."""
    data = outcome_tables()
    for t in data["tables"]:
        print_counts(t["title"], t["rows"])
        print()
    print(data["note"])
    print(COUNT_LEGEND)


def cmd_keys(_):
    for k in sorted(all_keys(load())):
        print(k)


def cmd_add(args):
    kv = parse_kv(args)
    for req in ("company", "role"):
        if req not in kv:
            sys.exit(f"add needs {req}=")
    wb = load(write=True)
    if key(kv["company"], kv["role"]) in all_keys(wb):
        sys.exit(f"already tracked: {kv['company']} | {kv['role']} (use update)")
    ws = wb["Pipeline"]
    bad = set(kv) - set(PIPELINE_COLS)
    if bad:
        sys.exit(f"unknown columns: {sorted(bad)}")
    check_values(kv)
    warn_enums(kv)
    row = ws.max_row + 1
    kv.setdefault("date_added", dt.date.today().isoformat())
    kv.setdefault("last_update", dt.date.today().isoformat())
    kv.setdefault("status", "SCOUTED")
    kv["id"] = next_id(ws, "id", wb["Archive"])
    if kv.get("sent_date") and not kv.get("follow_up_due"):
        kv["follow_up_due"] = (parse_date(kv["sent_date"]) + dt.timedelta(days=FOLLOW_UP_DAYS)).isoformat()
    for k, v in kv.items():
        set_cell(ws, row, k, v)
    write_formulas(ws, row)
    format_all(wb)
    save(wb)
    print(f"added Pipeline id {kv['id']}: {kv['company']} | {kv['role']}")


def cmd_update(args):
    if not args:
        sys.exit("update needs <id> field=value ...")
    rid, kv = args[0], parse_kv(args[1:])
    bad = set(kv) - set(PIPELINE_COLS)
    if bad:
        sys.exit(f"unknown columns: {sorted(bad)}")
    check_values(kv)
    wb = load(write=True)
    ws, target = find_by_id(wb, rid)
    if not target:
        sys.exit(f"no Pipeline or Archive row with id {rid}")
    moved = write_update(wb, ws, target, kv)
    format_all(wb)
    save(wb)
    print(f"updated {ws.title} id {rid}: {kv}")
    if moved:
        print(f"moved id {rid} from Archive back to Pipeline")


def pipeline_target(wb, rid):
    """(sheet, row, radar row or None) for a Pipeline or Archive id, or for an open Radar id, which is
    promoted to Pipeline first. Stops with one line when the row is gone."""
    if re.fullmatch(r"R\d+", rid):
        src = open_radar(wb, rid)
        ws, target = find_by_id(wb, promote_row(wb, src))
        return ws, target, src
    ws, target = find_by_id(wb, rid)
    if not target:
        stop(f"no Pipeline, Archive or Radar row with id {one_line(rid, 20)}")
    return ws, target, None


def cmd_sent(args):
    """He sent it himself: status SENT on the date he gave, with any other fields of the call. An open Radar row
    is promoted to Pipeline first. A row that is sent already, or past it, is refused and nothing is written."""
    if not args:
        sys.exit("sent needs <id> sent_date=YYYY-MM-DD [field=value ...]")
    rid, kv = args[0], parse_kv(args[1:])
    if not is_day(kv.get("sent_date", "")):
        sys.exit("sent needs sent_date=YYYY-MM-DD, the day he sent it")
    bad = set(kv) - set(PIPELINE_COLS)
    if bad or "status" in kv:
        sys.exit(f"sent takes sent_date and other columns, never status: {sorted(bad | ({'status'} & set(kv)))}")
    check_values(kv)
    wb = load(write=True)
    migrate_wb(wb)
    if not re.fullmatch(r"R\d+", rid):
        _, row = find_by_id(wb, rid)
        if row and str(row.get("status") or "").strip().upper() not in NOT_SENT:
            stop(f"{one_line(row.get('company'), 80)} {stage_phrase(row.get('status'))}, so nothing changed.")
    ws, target, _ = pipeline_target(wb, rid)
    write_update(wb, ws, target, dict(kv, status="SENT"))
    format_all(wb)
    save(wb)
    print(f"{one_line(target.get('company'), 80)} marked sent, {portable.day(dt.date.fromisoformat(kv['sent_date']))}.")


def cmd_outcome(args):
    """What happened on a role, by OUTCOMES: the status, a round for NEXT and INTERVIEW with words, one dated
    line in notes, for ANSWERED on a replied row next_action set to ANSWERED_NEXT (a room keeps its next round),
    and for their news a waiting line cleared. Prints one plain line of what changed."""
    if not args:
        sys.exit(f"outcome needs <id> what=<{'|'.join(OUTCOMES)}> [words=\"...\"] [day=YYYY-MM-DD]")
    rid, kv = args[0], parse_kv(args[1:])
    what = kv.pop("what", "").upper()
    words, day = words_arg(kv), day_arg(kv)
    if kv:
        sys.exit(f"outcome takes what, words and day, not {sorted(kv)}")
    if what not in OUTCOMES:
        sys.exit(f"what is one of {', '.join(OUTCOMES)}")
    wb = load(write=True)
    migrate_wb(wb)
    radar = re.fullmatch(r"R\d+", rid)
    if radar:
        src = open_radar(wb, rid)
        problem = outcome_problem(src.get("company"), "", what, radar=True)
    else:
        _, row = find_by_id(wb, rid)
        if not row:
            stop(f"no Pipeline, Archive or Radar row with id {one_line(rid, 20)}")
        problem = outcome_problem(row.get("company"), row.get("status"), what)
    if problem:
        stop(problem + ".")
    ws, target, _ = pipeline_target(wb, rid)
    to, _, label = OUTCOMES[what]
    company = one_line(target.get("company"), 80)
    kv = {"status": to} if to else {}
    before = str(target.get("status") or "").strip().upper()
    in_round = what in ("NEXT", "INTERVIEW") and bool(words)  # a round holds his words, so none is added without them
    if in_round:
        kv["rounds"] = with_round(target, day, words, room=before in ROOMS)
    elif before in ROOMS and (to is None or to in ROOMS) and (kept := kept_round(target, day)):
        kv["rounds"] = kept  # Next round with no words, Offer or I sent my answer on a room
    old = str(target.get("next_action") or "").strip()
    # A row that comes to a room leaves the to-do of its stage before behind: it is no round of the room, so a later
    # round never carries it in as the round on record. The note keeps it.
    moved_in = to in ROOMS and before not in ROOMS
    line = f"{day} What happened, {label}" + (f": {one_line(words)}" if words and not in_round else ".")
    if moved_in and old and not THEIR_MOVE.match(old):
        line += ("" if line.endswith((".", "!", "?")) else ".") + f" Its to-do until then: {one_line(old, 1000)}"
    kv["notes"] = with_note(target, line)
    if what == "ANSWERED" and before not in ROOMS:
        kv["next_action"] = ANSWERED_NEXT  # a room keeps its next_action: it holds the next round
    elif moved_in or (to in THEIR_NEWS and THEIR_MOVE.match(old)):
        kv["next_action"] = ""  # their news puts the move with him, so the line that it waits on them goes
    write_update(wb, ws, target, kv)
    format_all(wb)
    save(wb)
    if what == "ANSWERED":
        print(f"Noted that you answered {company}.")
    elif what == "NEXT" and before == "INTERVIEW":
        print(f"Added the next round to {company}." if in_round else f"Noted a next round on {company}.")
    elif what == "NEXT":
        print(f"Moved {company} to Interview, with the next round." if in_round else f"Moved {company} to Interview.")
    else:
        print(f"Moved {company} to {STATUS_LABELS[to]}.")


PASS_FROM = ("SCOUTED", "TO BUILD")  # the Pipeline stages Pass takes: not built yet


def cmd_pass(args):
    """He passed on a Pipeline role not built yet, from the page: status PARKED, one dated line in notes and
    next_action cleared. Prints one plain line."""
    if not args:
        sys.exit("pass needs <id> [day=YYYY-MM-DD]")
    rid, kv = args[0], parse_kv(args[1:])
    day = day_arg(kv)
    if kv:
        sys.exit(f"pass takes day, not {sorted(kv)}")
    wb = load(write=True)
    ws, target = find_by_id(wb, rid)
    if not target:
        stop(f"no Pipeline or Archive row with id {one_line(rid, 20)}")
    company = one_line(target.get("company"), 80)
    if str(target.get("status") or "").strip().upper() not in PASS_FROM:
        stop(f"{company} {stage_phrase(target.get('status'))}, so Pass does not fit it and nothing changed.")
    write_update(wb, ws, target, {"status": "PARKED", "next_action": "",
                                  "notes": with_note(target, f"{day} You passed on it on the page.")})
    format_all(wb)
    save(wb)
    print(f"Passed on {company}.")


def cmd_round_add(args):
    """One round of a room at INTERVIEW or OFFER, in his words as he wrote them, added last to rounds. An empty
    rounds cell gets the round on record first (with_round)."""
    if not args:
        sys.exit('round-add needs <id> words="<the round, in his words>" [day=YYYY-MM-DD]')
    rid, kv = args[0], parse_kv(args[1:])
    words, day = words_arg(kv), day_arg(kv)
    if kv:
        sys.exit(f"round-add takes words and day, not {sorted(kv)}")
    if not words:
        sys.exit("Write what the round is first, so nothing changed.")
    wb = load(write=True)
    migrate_wb(wb)
    ws, target = find_by_id(wb, rid)
    if not target:
        stop(f"no Pipeline or Archive row with id {one_line(rid, 20)}")
    company = one_line(target.get("company"), 80)
    if str(target.get("status") or "").strip().upper() not in ROOMS:
        stop(f"{company} {stage_phrase(target.get('status'))}, so it has no room to add a round to and nothing changed.")
    write_update(wb, ws, target, {"rounds": with_round(target, day, words, room=True)})
    format_all(wb)
    save(wb)
    print(f"Added a round to {company}.")


def cmd_send_mode(args):
    """How a role not yet sent goes in: one of SEND_MODES, on an open Radar row or a Pipeline row before SENT.
    It leaves last_update as it was, since the stage does not move, so another press from the same page still runs."""
    if len(args) != 2:
        sys.exit(f"send-mode needs <id> mode=<{'|'.join(SEND_MODES)}>")
    rid, kv = args[0], parse_kv(args[1:])
    mode = kv.get("mode", "")
    if set(kv) != {"mode"} or mode not in SEND_MODES:
        sys.exit(f"mode is one of {', '.join(SEND_MODES)}")
    wb = load(write=True)
    migrate_wb(wb)
    if re.fullmatch(r"R\d+", rid):
        src = open_radar(wb, rid)
        company = one_line(src.get("company"), 80)
        set_cell(wb["Radar"], src["_row"], "send_mode", mode)
    else:
        ws, target = find_by_id(wb, rid)
        if not target:
            stop(f"no Pipeline, Archive or Radar row with id {one_line(rid, 20)}")
        company = one_line(target.get("company"), 80)
        if str(target.get("status") or "").strip().upper() not in NOT_SENT:
            stop(f"{company} {stage_phrase(target.get('status'))}, so how it goes in is settled and nothing changed.")
        write_update(wb, ws, target, {"send_mode": mode, "last_update": target.get("last_update") or ""})
    format_all(wb)
    save(wb)
    print(f"How {company} goes in: {SEND_MODE_LINES[mode]}.")


def cmd_radar_add(args):
    kv = parse_kv(args)
    wb = load(write=True)
    ws = wb["Radar"]
    bad = set(kv) - set(RADAR_COLS)
    if bad:
        sys.exit(f"unknown columns: {sorted(bad)}")
    check_values(kv)
    if key(kv.get("company"), kv.get("role")) in all_keys(wb):
        print(f"skip (already tracked): {kv.get('company')} | {kv.get('role')}")
        return
    row = ws.max_row + 1
    kv.setdefault("date_found", dt.date.today().isoformat())
    kv["radar_id"] = f"R{next_id(ws, 'radar_id')}"
    for k, v in kv.items():
        set_cell(ws, row, k, v)
    format_all(wb)
    save(wb)
    print(f"radar {kv['radar_id']}: {kv.get('company')} | {kv.get('role')}")


def cmd_promote(args):
    rid = args[0] if args[0].startswith("R") else f"R{args[0]}"
    wb = load(write=True)
    src = radar_row(wb, rid)
    if not src:
        sys.exit(f"no Radar row {rid}")
    if src.get("pipeline_id"):
        sys.exit(f"{rid} already promoted to Pipeline id {src['pipeline_id']}")
    if src.get("send_mode"):
        migrate_wb(wb)  # his flip goes with the row, so Pipeline needs its column
    new_id = promote_row(wb, src)
    format_all(wb)
    save(wb)
    print(f"{rid} -> Pipeline id {new_id}")


def cmd_radar_decide(args):
    """Pass on an open Radar row: decision Pass, kept as a record. It refuses a row that has a decision
    or a pipeline id, a Pipeline id and any value but pass. Promote is the way to Build."""
    if not args:
        sys.exit("radar-decide needs <radar_id> decision=pass")
    rid, kv = args[0], parse_kv(args[1:])
    if not re.fullmatch(r"R\d+", rid):
        sys.exit(f"{rid} is not a Radar id. radar-decide takes a Radar row such as R12")
    if set(kv) != {"decision"} or kv["decision"] != "pass":
        sys.exit("radar-decide takes decision=pass and nothing else")
    wb = load(write=True)
    radar = wb["Radar"]
    src = next((d for d in rows(radar) if d.get("radar_id") == rid), None)
    if not src:
        sys.exit(f"no Radar row {rid}")
    if src.get("pipeline_id"):
        sys.exit(f"{rid} already promoted to Pipeline id {src['pipeline_id']}")
    if src.get("decision"):
        sys.exit(f"{rid} already has the decision {src['decision']}")
    set_cell(radar, src["_row"], "decision", "Pass")
    format_all(wb)
    save(wb)
    print(f"{rid} passed: {one_line(src.get('company'), 60)} | {one_line(src.get('role'), 80)}")


VERDICT_LINE = re.compile(r"(clean|honest stretch|stretch|pass)\. \S.{0,300}")


def cmd_radar_verdict(args):
    """A judge's verdict on an open Radar row: fit gets the fit, and why_it_fits gets "Judged <today>: <verdict>".
    The verdict is one of the four words, a period and one line, such as "honest stretch. Payments ops, no Dutch".
    It refuses a row that has a decision or a pipeline id, a Pipeline id, a fit off the list and any other field.
    Judging again on another day writes the new verdict over the old one, since the row is still open."""
    if not args:
        sys.exit('radar-verdict needs <radar_id> fit=<High|Medium|Low> verdict="<clean|honest stretch|stretch|pass>. <one line>"')
    rid, kv = args[0], parse_kv(args[1:])
    if not re.fullmatch(r"R\d+", rid):
        sys.exit(f"{one_line(rid, 20)} is not a Radar id. radar-verdict takes a Radar row such as R12")
    if set(kv) != {"fit", "verdict"}:
        sys.exit("radar-verdict takes fit= and verdict= and nothing else")
    if kv["fit"] not in FITS:
        sys.exit(f"fit is one of {', '.join(FITS)}, not {one_line(kv['fit'], 20)}")
    verdict = one_line(kv["verdict"])
    if not VERDICT_LINE.fullmatch(verdict):
        sys.exit('verdict starts with clean, honest stretch, stretch or pass, then a period and one line')
    wb = load(write=True)
    radar = wb["Radar"]
    src = next((d for d in rows(radar) if d.get("radar_id") == rid), None)
    if not src:
        sys.exit(f"no Radar row {rid}")
    if src.get("pipeline_id"):
        sys.exit(f"{rid} already promoted to Pipeline id {src['pipeline_id']}")
    if src.get("decision"):
        sys.exit(f"{rid} already has the decision {src['decision']}")
    set_cell(radar, src["_row"], "fit", kv["fit"])
    set_cell(radar, src["_row"], "why_it_fits", f"Judged {dt.date.today().isoformat()}: {verdict}")
    format_all(wb)
    save(wb)
    print(f"{rid} judged {kv['fit']}, {verdict.split('.')[0]}: {one_line(src.get('company'), 60)} | {one_line(src.get('role'), 80)}")


def cmd_archive(args):
    rid = args[0]
    wb = load(write=True)
    pipe, arch = wb["Pipeline"], wb["Archive"]
    src = next((d for d in rows(pipe) if str(d.get("id")) == str(rid)), None)
    if not src:
        sys.exit(f"no Pipeline row with id {rid}")
    copy_row(arch, arch.max_row + 1, src)
    keep = [d for d in rows(pipe) if d["_row"] != src["_row"]]
    rewrite_sheet(pipe, keep)
    format_all(wb)
    save(wb)
    print(f"archived id {rid}")


def cmd_due(_):
    wb = load()
    today = dt.date.today()
    for d in rows(wb["Pipeline"]):
        f = parse_date(d.get("follow_up_due"))
        if str(d.get("status")).upper() == "SENT" and isinstance(f, dt.date) and f <= today:
            print(f"{d['id']} | {d['company']} | {d['role']} | sent {parse_date(d.get('sent_date'))} | "
                  f"due {f} ({(today - f).days}d overdue)")


def cmd_protocol(_):
    for d in rows(load()["Protocol"]):
        print(f"## {d.get('rule')} ({parse_date(d.get('set_on')) or ''})\n{d.get('detail')}\n")


def cmd_protocol_set(args):
    kv = parse_kv(args)
    if not kv.get("rule") or not kv.get("detail"):
        sys.exit('protocol-set needs rule="..." detail="..."')
    kv.setdefault("set_on", dt.date.today().isoformat())
    wb = load(write=True)
    ws = wb["Protocol"]
    hit = next((d for d in rows(ws) if str(d.get("rule")).strip().upper() == kv["rule"].strip().upper()), None)
    row = hit["_row"] if hit else ws.max_row + 1
    for k in PROTOCOL_COLS:
        set_cell(ws, row, k, kv.get(k))
    format_all(wb)
    save(wb)
    print(("replaced" if hit else "added") + f" protocol rule: {kv['rule']}")


def cmd_protocol_del(args):
    kv = parse_kv(args)
    wb = load(write=True)
    ws = wb["Protocol"]
    keep = [d for d in rows(ws) if str(d.get("rule")).strip().upper() != kv.get("rule", "").strip().upper()]
    if len(keep) == len(rows(ws)):
        sys.exit(f"no protocol rule named {kv.get('rule')}")
    rewrite_sheet(ws, keep)
    format_all(wb)
    save(wb)
    print(f"deleted protocol rule: {kv['rule']}")


def cmd_history_scan(args):
    src = Path(args[0]).expanduser() if args else Path.home() / "Downloads"
    pat = re.compile(r"(resume|cv)", re.I)
    files = sorted(f for f in src.iterdir()
                   if f.is_file() and f.suffix.lower() in (".pdf", ".docx", ".tex") and pat.search(f.name)
                  )
    wb = load(write=True)
    if "History" not in wb.sheetnames:
        wb.create_sheet("History", index=wb.sheetnames.index("Protocol") + 1).append(HISTORY_COLS)
    ws = wb["History"]
    known = {d.get("path") for d in rows(ws)}
    pipe = wb["Pipeline"]
    slugs = {norm(d.get("build_slug")).replace(" ", ""): d for d in rows(pipe) if d.get("build_slug")}
    added = linked = 0
    for f in files:
        if str(f) in known:
            continue
        m = re.match(r"(.*?)[ _-]*(resume|cv)\b", f.stem, re.I)
        target = (m.group(1) if m else f.stem).strip(" _-") or "(generic)"
        row = ws.max_row + 1
        rec = {"file_date": dt.date.fromtimestamp(f.stat().st_mtime).isoformat(), "target": target,
               "file_name": f.name, "format": f.suffix.lstrip(".").lower(), "path": str(f)}
        hit = slugs.get(norm(target).replace(" ", ""))
        if hit:
            rec["pipeline_id"] = hit["id"]
            if not hit.get("cv_file") or (str(hit.get("cv_file")).endswith(".docx") and f.suffix == ".pdf"):
                set_cell(pipe, hit["_row"], "cv_file", str(f))
                hit["cv_file"] = str(f)
                linked += 1
        for k, v in rec.items():
            set_cell(ws, row, k, v)
        added += 1
    format_all(wb)
    save(wb)
    print(f"history: {added} new files indexed from {src}, {linked} Pipeline rows linked to their resume")


def cmd_sweep(args):
    """SENT rows with no news NO_RESPONSE_DAYS after sent_date -> NO RESPONSE, moved to Archive.
    Standing rule agreed with the candidate 2026-09-11. Run at session start. --dry-run to preview."""
    dry = "--dry-run" in args
    low = LIMITS["replies.no_response_days"][0]
    if NO_RESPONSE_DAYS < low:  # a hand edit past the switch's limits would archive every sent role at once
        sys.exit(f"replies.no_response_days is {NO_RESPONSE_DAYS}, under its floor of {low} days, so the sweep "
                 "closed nothing. Set it back with python3 scripts/controls.py set.")
    wb = load(write=not dry)
    pipe, arch = wb["Pipeline"], wb["Archive"]
    today = dt.date.today()
    stale = []
    for d in rows(pipe):
        sd = parse_date(d.get("sent_date"))
        if str(d.get("status")).upper() == "SENT" and isinstance(sd, dt.date) \
                and (today - sd).days >= NO_RESPONSE_DAYS:
            stale.append(d)
    for d in stale:
        print(f"{'would close' if dry else 'closed'}: {d['id']} | {d['company']} | {d['role']} | sent {sd_str(d)}")
    if dry or not stale:
        print(f"{len(stale)} row(s) past {NO_RESPONSE_DAYS} days with no news")
        return
    for d in stale:
        row = arch.max_row + 1
        d["status"] = "NO RESPONSE"
        d["last_update"] = today.isoformat()
        d["notes"] = f"{d.get('notes') or ''} | {today.isoformat()}: auto-closed NO RESPONSE after {NO_RESPONSE_DAYS} days with no news (rule 2026-09-11). Reopen with update if they reply.".strip(" |")
        copy_row(arch, row, d)
    ids = {d["_row"] for d in stale}
    rewrite_sheet(pipe, [d for d in rows(pipe) if d["_row"] not in ids])
    format_all(wb)
    save(wb)
    print(f"{len(stale)} row(s) moved to Archive as NO RESPONSE")


def sd_str(d):
    return parse_date(d.get("sent_date"))


def cmd_format(_):
    wb = load(write=True)
    format_all(wb)
    save(wb)
    print("formatted")


def cmd_migrate(_):
    """Add any header cell from the column lists that Pipeline, Archive or Radar lacks, at the
    end of the header row. Existing columns never move. Safe to run again."""
    wb = load(write=True)
    added = migrate_wb(wb)
    if not added:
        print("nothing to add")
        return
    format_all(wb)
    save(wb)
    print("\n".join(added))


COMMANDS = {"list": cmd_list, "find": cmd_find, "exists": cmd_exists, "keys": cmd_keys,
            "add": cmd_add, "update": cmd_update, "radar-add": cmd_radar_add,
            "promote": cmd_promote, "radar-decide": cmd_radar_decide, "radar-verdict": cmd_radar_verdict,
            "sent": cmd_sent, "outcome": cmd_outcome, "round-add": cmd_round_add, "send-mode": cmd_send_mode, "pass": cmd_pass, "archive": cmd_archive, "due": cmd_due, "format": cmd_format,
            "protocol": cmd_protocol, "protocol-set": cmd_protocol_set, "protocol-del": cmd_protocol_del,
            "history-scan": cmd_history_scan, "sweep": cmd_sweep, "migrate": cmd_migrate,
            "show": cmd_show, "queue": cmd_queue, "yours": cmd_yours, "count": cmd_count, "outcomes": cmd_outcomes}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]](sys.argv[2:])
