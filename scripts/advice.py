#!/usr/bin/env python3
"""Advice about you: 3 to 8 cards on your applications, your rooms, your career and your presence, for Home and the
Profile tab of the control page.

Usage
  python3 scripts/advice.py facts                    what the cards rest on, one line each, as the session reads them
  python3 scripts/advice.py write <cards.json>       check the cards and write them for the page
  python3 scripts/advice.py show                     the open cards, one line each
  python3 scripts/advice.py aside <card id> <at>     set a card aside, as his Not now on the page asks

The weekly diagnosis (scripts/diagnose.py) is about the system. Advice is about him: his roles, his rooms and his
career. It is one more step of the Monday diagnosis session, by the prompt of the diagnose action in
config/actions.toml, so it has no timer of its own. The press Read it again (the advise action) runs it in the
middle of a week, after a room or a reply. Nothing else starts it, so nothing chases him.

  1. python3 scripts/advice.py facts prints where he stands, his rooms and their next rounds, the replies that wait
     on him, the roles judged and not built, the roles built and not sent, the outcomes by lane, place and CV with
     their sample sizes, the gaps the judge named most and how those roles ended, the sentences that decided his
     rejections, the lessons of the Protocol, his room scores, his presence, the panel's scores, this week's
     findings, the cards he set aside and what came of the open ones. A source that is missing gives nothing, so a
     new person's kit works from its tracker alone.
  2. Write 3 to 8 cards into one JSON file: a list, or {"cards": [...]}, each with
       topic     applications, interviews, career or presence
       title     one line: what it found
       evidence  the numbers, with roles named by company, never by row id
       rests_on  how many roles the numbers rest on, a whole number
       source    where it comes from, in his words, such as your rooms since April or your sends since August
       press     {"action", "args"}: one press of PRESSES with its arguments filled in, or null for none. A Prepare
                 me or a Debrief may carry a seed line as notes. A Build leaves gambling_ok out: the page asks him
       tie       the id of this week's finding it builds on, or "". A system finding stays on Insights
     Every text is one plain line to him as you, with no em dash, double hyphen, semicolon, file, command, column
     key, code, row id or question. A card never counts, raises or chases a follow-up or a silence, never pushes a
     drill, never asks a date, never names salary, never makes a visa, a place or a contact a gate, never changes
     his profile and never reverses a call of his. It never proposes a change to the system: that is a finding.
  3. python3 scripts/advice.py write <file>. It checks each card, refuses a card he set aside or one that repeats a
     finding with no tie, gives each an id aYYYYMMDD-n and writes logs/advice/latest.json and
     logs/advice/<YYYY-MM-DD>.json: {"week", "made", "facts", "cards": [{"id", "topic", "title", "evidence",
     "rests_on", "source", "press", "tie"}]}. A card written again the same day, by the same title, keeps its id.

What came of a card is read from the press ledger (logs/actions/): a press of the same action on the same rows made
after the card was written. The page shows it below the open cards, with the day and the press's line.

Not now. The page saves his Not now as a change of kind advice, changes/advice.<card id> with at. The Apply steps of
scripts/control_page.py set it aside with aside(), which writes logs/advice/state.json:
{"aside": {card id: {"at", "on", "topic", "title", "rows"}}}. The page hides the card from its own save at once. A
card set aside stays aside: write refuses, for good, a card of the same topic on the same roles, or of nearly the
same title. Nothing here writes the tracker, canon, a story or the system.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls  # noqa: E402
import diagnose  # noqa: E402
import map_work  # noqa: E402
import run_job  # noqa: E402

TOPICS = ("applications", "interviews", "career", "presence")
FIELDS = ("topic", "title", "evidence", "rests_on", "source", "press", "tie")
LIMITS = {"title": 120, "evidence": 600, "source": 160}
FEWEST, MOST = 3, 8
CARD_ID = re.compile(r"a\d{8}-\d{1,2}")
SAVED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?Z?")  # the at a save on the page carries
PRESSES = ("build", "build-part", "judge", "judge-row", "prep", "debrief", "replies-read", "send-chrome")
OPTIONAL = ("notes", "gambling_ok")
SIMILAR = 0.6  # the share of title words two cards hold in common to be one card
GAP_SENT = ("SENT", "REPLIED", "INTERVIEW", "OFFER", "HIRED", "OFFER DECLINED", "REJECTED", "NO RESPONSE", "WITHDRAWN", "CLOSED")
LISTED = 12  # roles a fact names by company

# The rules each card keeps, each one line the session reads when a card is refused.
CHASE = re.compile(r"follow.?up|\bnudg|\bchas(?:e|es|ing)\b|\bremind|\bno (?:reply|answer|response|news)\b|\bunanswered|"
                   r"\bsilen|\bcheck(?:ing)? in\b|\bping\b|\bgone quiet|\bhear(?:d)? back|\bwaiting on them\b", re.I)
CODE = re.compile(r"\b(?:[ei]\d{1,4}|[TYR]\d{1,4}|[ad]\d{8}-\d{1,2}|rows? \d{1,5})\b")
RULES = (
    (CHASE, "is about a follow-up or a silence, which a card never counts, raises or chases"),
    (CODE, "holds a code or a row id. Name the role by its company and the thing in plain words"),
    (re.compile(r"\?|\bwhat (?:date|time|day)\b|\bwhen (?:is|are|will|do|can) you\b", re.I),
     "asks something. A card says what it found and never asks, and never asks a date"),
    (re.compile(r"\bvisa|\bsponsor|work permit|right to work|work authori[sz]|\breferr(?:al|als|ed)\b", re.I),
     "brings in a visa, a sponsor or a referral, which is never a gate or a flag"),
    (re.compile(r"\b(?:need|needs|needed|without|wait(?:s|ing)? for|only (?:with|through)|first (?:get|find))\b[^.]{0,30}"
                r"\b(?:contact|connection|intro|insider)", re.I),
     "makes a contact a precondition, and you apply without one"),
    (re.compile(r"\b(?:stop (?:applying|sending)|drop|avoid|skip|leave out|give up on|no more)\b[^.]{0,40}\b(?:region|"
                r"country|countries|city|cities|places?|markets?|location|gulf|europe|egypt|malaysia|singapore|asia|dubai|"
                r"uae|saudi|belgium|netherlands|remote|abroad|relocat)", re.I),
     "tells you to drop a place, and a place is never a gate"),
    (re.compile(r"\b(?:change|rewrite|edit|update|add|remove|drop|fix|correct)\b[^.]{0,30}\b(?:your profile|canon|"
                r"your stor(?:y|ies)|your claims?|your facts)\b", re.I),
     "changes your profile, which only you change, from the Profile tab"),
    (re.compile(r"\bdrill|\bmock\b|\brehears", re.I), "pushes a drill or a mock, which runs only when you ask"),
    (re.compile(r"\bsalar|\bcompensation\b|\bpay (?:band|range|expectation)", re.I), "names salary, which is never volunteered"),
)
# The gaps the judge names, by theme, so a fact can say how the roles that named one ended
GAP_THEMES = (
    ("leading other product managers", r"PM.?management|manag\w* (?:other )?PMs|lead\w* PMs|people management|managing (?:a )?(?:product )?team"),
    ("consumer scale", r"consumer|\bB2C\b|\bDAU\b|\bMAU\b|millions of (?:users|customers)"),
    ("a top-tier name", r"pedigree|\bMBB\b|top.tier|FAANG|brand gap|tier.one"),
    ("the function's own tenure", r"tenure|identity|\bnative\b|practitioner"),
    ("a language", r"\bDutch|\bFrench|\bGerman|\bArabic|\bSpanish|\bMandarin|language"),
    ("a degree", r"\bdegree|\bPhD|\bMBA\b|master's"),
    ("years of experience", r"\b\d{1,2}\s*\+?\s*(?:yr|years?)\b"),
    ("data or ML depth", r"\bdata\b|\bML\b|machine learning|\bAI\b"),
)
LESSON_RULE = re.compile(r"GAP|CONVERTED|PEDIGREE|TWO METRICS|DRIFT|TARGETING|NEVER DIAGNOSE", re.I)


def logs_dir():
    return run_job.LOGS / "advice"


def latest_path():
    return logs_dir() / "latest.json"


def state_path():
    return logs_dir() / "state.json"


def _read_json(p, default):
    try:
        got = json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except ValueError as e:
        raise SystemExit(f"{controls.rel(p)} is not JSON: {e}")
    return got if isinstance(got, type(default)) else default


def read_latest():
    """latest.json, or None when no advice was written yet."""
    d = _read_json(latest_path(), {})
    return d if isinstance(d.get("cards"), list) else None


def read_state():
    d = _read_json(state_path(), {})
    aside = d.get("aside") if isinstance(d.get("aside"), dict) else {}
    return {"aside": {k: v for k, v in aside.items() if isinstance(v, dict)}}


def rows_of(card):
    """The tracker ids a card's press names: its rows, its row or its Radar id."""
    args = ((card or {}).get("press") or {}).get("args") or {}
    return [x for k in ("rows", "row", "radar_id") for x in str(args.get(k) or "").split()]


# ---------- the facts ----------

def _no_chase(text):
    """A line from the tracker with every sentence about a follow-up or a silence left out."""
    keep = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(str(text or "").split())) if s and not CHASE.search(s)]
    return " ".join(keep)[:240].rstrip(" .")


def _day(v):
    return diagnose._day(v)


def _status(d):
    return str(d.get("status") or "").upper()


def _name(d):
    import tracker
    return f"{tracker.one_line(d.get('company'), 60)}, {tracker.one_line(d.get('role'), 70)} (row {d.get('id')})"


def _next_round(d, today):
    """The first day of today or later a room's next action or its rounds name, or None. A round they cancelled or
    moved is history and names no day, and once a round is marked the line on record is no round either, as the page
    reads the room (page_model.read_room, C2 of T27). A round not marked names its day wherever it was written, so a
    later round he added before the one they cancelled is still the next one. A move he wrote is not read here."""
    import page_model
    import tracker
    base = _day(d.get("last_update")) or today
    try:
        rounds = tracker.parse_rounds(d.get("rounds"))
    except ValueError:
        rounds = []
    marked = any(tracker.is_cancelled(r) for r in rounds)
    texts = [] if marked else [(str(d.get("next_action") or ""), base)]
    texts += [(r.get("said", ""), _day(r.get("at")) or base) for r in rounds if not tracker.is_cancelled(r)]
    days = [day for text, b in texts for day, _ in page_model.room_dates(text, b, today) if day >= today]
    return min(days) if days else None


def facts(today=None):
    """What the cards rest on, as {name: number or short line}. Each source is read on its own, and one that is
    missing or broken gives a line or nothing, never a stop."""
    import tracker
    today = today or dt.date.today()
    out = {}
    wb = tracker.load()
    pipe, arch = tracker.rows(wb["Pipeline"]), tracker.rows(wb["Archive"])
    rows = pipe + arch
    safe = lambda name, fn: diagnose._safe(out, name, fn)

    def stand():
        sends, positive, rejected = tracker.outcome_tables(wb)["total"]
        by = {}
        for d in rows:
            by[_status(d)] = by.get(_status(d), 0) + 1
        return {"sent": sends, "positive replies": positive, "rejected": rejected,  # a silence is never counted
                "rooms open": by.get("INTERVIEW", 0) + by.get("OFFER", 0), "replies open": by.get("REPLIED", 0),
                "built, not sent": by.get("BUILT", 0), "to build": by.get("TO BUILD", 0)}
    safe("where you stand", stand)

    def rooms():
        got = {}
        prep = {}
        try:
            import personal_page
            prep = {str(b.get("row")): b.get("prep") or [] for b in personal_page.rooms(rows).get("booked", [])}
        except Exception:  # noqa: BLE001 a prep pack is a detail, never a stop
            pass
        for d in rows:
            if _status(d) not in tracker.ROOMS:
                continue
            nxt = _next_round(d, today)
            try:
                rounds = tracker.parse_rounds(d.get("rounds"))
            except ValueError:
                rounds = []
            off = sum(tracker.is_cancelled(r) for r in rounds)
            got[_name(d)] = (f"next: {_no_chase(d.get('next_action')) or 'none on record'}. Next round "
                             + (f"{nxt.isoformat()}, in {(nxt - today).days} days" if nxt else "not on record")
                             + f". Rounds on record: {len(rounds)}" + (f", {off} of them cancelled or moved by them" if off else "")
                             + f". Prep pack: {'yes' if prep.get(str(d.get('id'))) else 'none'}.")
        return got or {"none": 0}
    safe("room", rooms)

    def replies():
        got = {_name(d): f"last news {_day(d.get('last_update'))}. Next: {_no_chase(d.get('next_action')) or 'none on record'}"
               for d in rows if _status(d) == "REPLIED"}
        return got or {"none": 0}
    safe("reply that waits on you", replies)

    def to_build():
        import page_model
        judged = []
        for d in tracker.rows(wb["Radar"]):
            if d.get("decision") or d.get("pipeline_id"):
                continue
            line = str(d.get("why_it_fits") or "")
            m = re.match(r"Judged \S+\s*(.*)", line)
            word = page_model._verdict(m.group(1))[0] if m else ""
            if word in ("clean", "honest stretch"):
                judged.append(f"{tracker.one_line(d.get('company'), 50)} ({d.get('radar_id')}, {word})")
        built = [f"{tracker.one_line(d.get('company'), 50)} (row {d.get('id')}, {page_model._verdict(d.get('verdict'))[0] or 'no verdict'})"
                 for d in pipe if _status(d) == "TO BUILD"]
        both = built + judged
        return {"count": len(both), "first": ", ".join(both[:LISTED]) or "none"}
    safe("judged and not built", to_build)

    def to_send():
        b = [f"{tracker.one_line(d.get('company'), 50)} (row {d.get('id')})" for d in pipe if _status(d) == "BUILT"]
        return {"count": len(b), "first": ", ".join(b[:LISTED]) or "none"}
    safe("built and not sent", to_send)

    def outcomes():
        got = {}
        t = tracker.outcome_tables(wb)
        for table in t["tables"]:
            for name, sends, positive, rejected in table["rows"]:
                if sends >= 10:
                    got[f"{table['title'].lower()} {name}"] = f"{positive} positive, {rejected} rejected of {sends} sent"
        got["note"] = t.get("note", "")
        return got
    safe("outcome by", outcomes)

    def gaps():
        got = {}
        sent = [d for d in rows if _status(d) in GAP_SENT and d.get("gap_named")]
        for theme, rx in GAP_THEMES:
            hit = [d for d in sent if re.search(rx, str(d["gap_named"]), re.I)]
            if hit:
                pos = sum(_status(d) in tracker.POSITIVE_REPLIES for d in hit)
                rej = sum(_status(d) == "REJECTED" for d in hit)
                got[theme] = f"named on {len(hit)} sent roles: {pos} positive, {rej} rejected"
        got["sent roles with a gap named"] = len(sent)
        return got
    safe("gap named", gaps)

    def rejections():
        import replies
        p = replies.mails_path()
        by_id = {str(d.get("id")): d for d in rows}
        got = []
        for line in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if not isinstance(m, dict):  # a line that is no mail is passed over, never the end of the fact
                continue
            day = _day(m.get("date"))
            if m.get("kind") != "rejection" or not m.get("said") or not day or (today - day).days > 90:
                continue
            if m.get(replies.NO_ROLE):  # he said it is about none of his roles (his None of these), so it is no rejection of his
                continue
            who = tracker.one_line((by_id.get(str(m.get("row"))) or {}).get("company") or m.get("from"), 50)
            got.append((day, f"{day.isoformat()} {who}: {tracker.one_line(m['said'], 240)}"))
        got.sort(reverse=True)
        return {str(n): line for n, (_, line) in enumerate(got[:10], 1)}
    safe("rejection that said why", rejections)

    def lessons():
        return {tracker.one_line(d.get("rule"), 60): _no_chase(tracker.one_line(d.get("detail"), 360))
                for d in tracker.rows(wb["Protocol"]) if LESSON_RULE.search(str(d.get("rule") or ""))
                and "RETIRED" not in str(d.get("detail") or "")[:20]}
    if "Protocol" in wb.sheetnames:
        safe("lesson on record", lessons)

    def room_scores():
        import personal_page
        items = personal_page.rooms(rows).get("items") or []
        scores = {}
        for r in items:
            for x in r.get("rubric") or []:
                scores.setdefault(x["item"], []).append(int(x["score"]))
        got = {k: f"{sum(v) / len(v):.1f} of 5 over {len(v)} rooms" for k, v in sorted(scores.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))}
        for n, r in enumerate(items[:4], 1):
            got[f"room {n}"] = f"{r.get('date')} {r.get('who')}: {_no_chase(tracker.one_line(r.get('outcome'), 120)) or 'outcome not on record'}"
        return got
    safe("room score", room_scores)

    def presence():
        import personal_page
        p = personal_page.presence()
        got = {}
        for a in p.get("angles") or []:
            sc = ", ".join(f"{s.get('where')} {s.get('now')} of 10" for s in a.get("scores") or [])
            if sc:
                got[tracker.one_line(a.get("title"), 60)] = sc
        where = {}
        for f in p.get("items") or []:
            where[str(f.get("where") or "")] = where.get(str(f.get("where") or ""), 0) + 1
        got.update({f"to change on {k}": v for k, v in where.items() if k})
        if got and p.get("read_on"):
            got["read on"] = p["read_on"]
        return got
    safe("presence", presence)

    def panel():
        got = {tracker.one_line(d.get("company"), 50): tracker.one_line(d.get("panel_scores"), 120) for d in rows if d.get("panel_scores")}
        return got or {"none": 0}
    safe("panel score", panel)

    def findings():
        d = diagnose.read_latest() or {}
        return {f.get("id"): f"{f.get('area')}: {f.get('title')}" for f in d.get("findings") or [] if isinstance(f, dict)}
    safe("this week's finding", findings)

    def aside():
        return {k: f"{v.get('topic', '')}: {v.get('title', '')}" + (f" (rows {' '.join(v['rows'])})" if v.get("rows") else "")
                for k, v in read_state()["aside"].items()}
    safe("set aside by you, never write again", aside)

    def cards():
        d = read_latest() or {}
        done = came(d.get("cards") or [], d.get("made"))
        return {c.get("id"): f"{c.get('topic')}: {c.get('title')}. " + (done[c["id"]]["line"] if c.get("id") in done else "Not pressed.")
                for c in d.get("cards") or [] if isinstance(c, dict)}
    safe("open card", cards)
    return out


# ---------- the check ----------

def _why_text(v, limit):
    why = diagnose._bad_text(v, limit)
    if why:
        return why
    return next((line for rx, line in RULES if rx.search(v)), "")


def _words(t):
    return {w for w in re.findall(r"[a-z0-9]+", str(t).lower()) if len(w) > 2}


def similar(a, b):
    x, y = _words(a), _words(b)
    return bool(x and y) and len(x & y) / len(x | y) >= SIMILAR


def _tracker_rows():
    """{id: (sheet, row)} of every Pipeline, Archive and Radar row."""
    import tracker
    wb = tracker.load()
    got = {str(d.get("id")): ("Pipeline", d) for d in tracker.rows(wb["Pipeline"])}
    got.update({str(d.get("id")): ("Archive", d) for d in tracker.rows(wb["Archive"])})
    got.update({str(d.get("radar_id")): ("Radar", d) for d in tracker.rows(wb["Radar"])})
    return got


def check_press(p, known=None):
    """The press of a card, checked as the runner would take it, or None. Raises SystemExit with one line."""
    if p in (None, "", {}):
        return None
    if not isinstance(p, dict) or set(p) - {"action", "args"}:
        raise SystemExit("press is {action, args}, or null for none")
    acts = {a["id"]: a for a in map_work.actions()}
    aid = p.get("action")
    if aid not in PRESSES or aid not in acts:
        raise SystemExit(f"press {str(aid)[:40]!r} is not one a card may offer. It is one of {', '.join(PRESSES)}")
    a, args = acts[aid], p.get("args") or {}
    spec = a.get("args") or {}
    if not isinstance(args, dict) or set(args) - set(spec):
        raise SystemExit(f"press {aid} takes only {', '.join(spec) or 'no arguments'}")
    pair = {"row", "radar_id"} <= set(spec)
    out = {}
    for name, pat in spec.items():
        v = args.get(name, "")
        if not isinstance(v, str):
            raise SystemExit(f"press {aid}: {name} is text")
        if not v and (name in OPTIONAL or (pair and name in ("row", "radar_id"))):
            continue
        if not re.fullmatch(pat, v):
            raise SystemExit(f"press {aid}: {name} {v[:40]!r} does not fit")
        out[name] = v
    if pair and bool(out.get("row")) == bool(out.get("radar_id")):
        raise SystemExit(f"press {aid} names one role, by row or by radar_id")
    if aid == "build" and out.pop("gambling_ok", ""):
        raise SystemExit("press build leaves gambling_ok out. The page asks you before it builds a gambling role")
    ids = [x for k in ("rows", "row", "radar_id") for x in str(out.get(k) or "").split()]
    if known is None and ids:
        known = _tracker_rows()
    known = known or {}
    for i in ids:
        sheet, d = known.get(i, (None, None))
        if d is None:
            raise SystemExit(f"press {aid}: {i} is no role in the tracker")
        if sheet == "Radar":
            if d.get("decision") or d.get("pipeline_id"):
                raise SystemExit(f"press {aid}: {i} is decided already")
        elif a.get("from") and _status(d) not in a["from"]:
            raise SystemExit(f"press {aid}: {i} is at {_status(d) or 'no status'}, and the press takes {', '.join(a['from'])}")
    return {"action": aid, "args": out}


def check(cards, day, findings=None, state=None, known=None):
    """The cards, checked and numbered. Raises SystemExit with one line on the first that does not fit."""
    if isinstance(cards, dict):
        cards = cards.get("cards")
    if not isinstance(cards, list) or not FEWEST <= len(cards) <= MOST:
        raise SystemExit(f"write takes {FEWEST} to {MOST} cards, as a list or under cards")
    if findings is None:
        findings = [f for f in (diagnose.read_latest() or {}).get("findings") or [] if isinstance(f, dict)]
    aside = (state or read_state())["aside"]
    if known is None and any(isinstance(c, dict) and c.get("press") for c in cards):
        known = _tracker_rows()  # read once for every card's press
    out = []
    for n, c in enumerate(cards, 1):
        where = f"card {n}"
        if not isinstance(c, dict):
            raise SystemExit(f"{where} is not an object")
        extra = set(c) - set(FIELDS) - {"id"}
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        if c.get("topic") not in TOPICS:
            raise SystemExit(f"{where}: topic is one of {', '.join(TOPICS)}")
        for k, limit in LIMITS.items():
            why = _why_text(c.get(k), limit)
            if why:
                raise SystemExit(f"{where}: {k} {why}")
        if not re.search(r"\d", c["evidence"]):
            raise SystemExit(f"{where}: evidence gives the numbers it rests on")
        n_rows = c.get("rests_on")
        if not isinstance(n_rows, int) or isinstance(n_rows, bool) or not 0 <= n_rows <= 100000:
            raise SystemExit(f"{where}: rests_on is the number of roles it rests on, a whole number")
        tie = c.get("tie") or ""
        tied = next((f for f in findings if f.get("id") == tie), None)
        if tie and tied is None:
            raise SystemExit(f"{where}: tie {str(tie)[:30]!r} is not a finding of this week")
        if tied and tied.get("area") == "system":
            raise SystemExit(f"{where}: a system finding stays on Insights, so tie no card to it")
        title = " ".join(c["title"].split())
        if not tie and any(similar(title, f.get("title", "")) for f in findings):
            raise SystemExit(f"{where}: it repeats a finding of this week. Tie it to that finding or leave it out")
        try:
            press = check_press(c.get("press"), known)
        except SystemExit as e:
            raise SystemExit(f"{where}: {e}")
        card = {"id": "", "topic": c["topic"], "title": title, "evidence": " ".join(c["evidence"].split()),
                "rests_on": n_rows, "source": " ".join(c["source"].split()), "press": press, "tie": tie}
        for k, v in aside.items():
            rows = set(rows_of(card))
            if v.get("topic") == card["topic"] and ((rows and rows == set(v.get("rows") or [])) or similar(title, v.get("title", ""))):
                raise SystemExit(f"{where}: you set this card aside on {v.get('on', 'a day before')}, and it stays aside")
        if any(similar(title, x["title"]) for x in out):
            raise SystemExit(f"{where}: its title is nearly the title of another card")
        out.append(card)
    return out


# ---------- what came of a card ----------

def came(cards, made=None):
    """{card id: {"on", "status", "line"}} for each card whose press ran after the card was written: an entry of the
    ledger with the same action and a row of the card, or the same action when it names no row."""
    made_day = str(made or "")[:10]
    got = {}
    ledger = [e for e in map_work.ledger() if str(e.get("started") or e.get("at") or "")[:10] >= made_day]
    for c in cards or []:
        if not isinstance(c, dict) or not c.get("press"):
            continue
        aid, rows = c["press"].get("action"), set(rows_of(c))
        for e in reversed(ledger):
            if e.get("action") != aid:
                continue
            args = e.get("args") or {}
            mine = {x for k in ("rows", "row", "radar_id") for x in str(args.get(k) or "").split()}
            if (rows and rows & mine) or (not rows and not mine):
                cut = map_work.is_cut(e)
                status = "cut" if cut else str(e.get("status") or "")
                line = map_work.CUT_OFF if cut else (str(e.get("summary") or "") or ("Running." if status == "running" else ""))
                got[c["id"]] = {"on": str(e.get("finished") or e.get("started") or "")[:10], "status": status, "line": line}
                break
    return got


# ---------- the commands ----------

def _write_json(p, data):
    diagnose._write_json(p, data)


def cmd_facts(args, today=None):
    if args:
        return usage()
    today = today or dt.date.today()
    print(f"What the advice rests on, {today.isoformat()}:")
    for k, v in facts(today).items():
        print(f"{k}: {v}")
    return 0


def cmd_write(args, today=None, now=None):
    if len(args) != 1:
        return usage()
    today = today or dt.date.today()
    now = now or dt.datetime.now()
    try:
        raw = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"write: {args[0]} does not read as JSON: {e}", file=sys.stderr)
        return 1
    try:
        found = check(raw, today)
    except SystemExit as e:
        print(f"write: {e}", file=sys.stderr)
        return 1
    dated = logs_dir() / f"{today.isoformat()}.json"
    before = _read_json(dated, {}) if dated.exists() else {}
    earlier = [c for c in before.get("cards") or [] if isinstance(c, dict) and isinstance(c.get("id"), str)]
    kept = {c.get("title"): c["id"] for c in earlier}
    taken = {c["id"] for c in earlier}  # an id once given today never names another card
    stem = f"a{today.strftime('%Y%m%d')}-"
    n = 0
    for c in found:
        if c["title"] in kept:
            c["id"] = kept[c["title"]]
            continue
        n += 1
        while f"{stem}{n}" in taken:
            n += 1
        c["id"] = f"{stem}{n}"
        taken.add(c["id"])
    data = {"week": diagnose.week_of(today), "made": now.strftime("%Y-%m-%d %H:%M"), "facts": facts(today), "cards": found}
    _write_json(dated, data)
    _write_json(latest_path(), data)
    print(f"Wrote {len(found)} advice cards to {controls.rel(latest_path())} and {dated.name}.")
    return 0


def find_card(cid):
    """A card by its id, from the last advice or a dated copy, or None."""
    for p in [latest_path()] + sorted(logs_dir().glob("????-??-??.json"), reverse=True):
        d = _read_json(p, {})
        c = next((c for c in d.get("cards") or [] if isinstance(c, dict) and c.get("id") == cid), None)
        if c:
            return c
    return None


def aside(cid, at, today=None):
    """Set a card aside for good, from his Not now. Returns one line for him. A card set aside at this at already
    changes nothing."""
    if not CARD_ID.fullmatch(str(cid)) or not SAVED_AT.fullmatch(str(at)):
        raise SystemExit("aside takes a card id, such as a20261109-2, and the at of his save")
    today = today or dt.date.today()
    state = read_state()
    have = state["aside"].get(cid)
    card = find_card(cid)
    title = (card or {}).get("title") or (have or {}).get("title") or ""
    if have and have.get("at") == at:
        return f"Set aside already: {title or 'a card no longer on record'}."
    state["aside"][cid] = {"at": at, "on": today.isoformat(), "topic": (card or {}).get("topic", ""), "title": title,
                           "rows": rows_of(card)}
    _write_json(state_path(), state)
    return f"Set aside: {title}." if title else "Set aside a card no longer on record, so it cannot come back."


def waiting(split_dir):
    """[(card id, body)] of each Not now the page saved that state.json does not hold yet, from the split folder."""
    d = Path(split_dir) / "advice"
    state = read_state()["aside"]
    out = []
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            body = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(body, dict) and body.get("choice") == "aside" and (state.get(f.stem) or {}).get("at") != body.get("at"):
            out.append((f.stem, body))
    return out


def cmd_aside(args, today=None):
    if len(args) != 2:
        return usage()
    try:
        print(aside(args[0], args[1], today))
    except SystemExit as e:
        print(f"aside: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_show(args):
    if args:
        return usage()
    d = read_latest()
    if d is None:
        print("No advice yet.")
        return 0
    gone = read_state()["aside"]
    print(f"Advice of {d.get('made')}:")
    for c in d["cards"]:
        mark = " (set aside)" if c.get("id") in gone else ""
        press = f" [{c['press']['action']}]" if c.get("press") else ""
        print(f"{c.get('id')} {c.get('topic')}: {c.get('title')}{press}{mark}")
    return 0


def usage():
    print(__doc__.strip(), file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    cmds = {"facts": cmd_facts, "write": cmd_write, "show": cmd_show, "aside": cmd_aside}
    if not argv or argv[0] not in cmds:
        return usage()
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
