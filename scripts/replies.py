#!/usr/bin/env python3
"""Match mails from his inbox to tracker rows. Read-only on mail: nothing here sends, drafts,
labels, archives or deletes, and the script has no network at all.

Usage
  python3 scripts/replies.py query                       the Gmail search for new hiring mail, from the senders and subjects
  python3 scripts/replies.py match <mails.json>          each mail: its kind, its tracker row, the update it calls for
  python3 scripts/replies.py match <mails.json> --write  also writes the clear ones through tracker.py update
  python3 scripts/replies.py place <mail id> <row id>    log a mail the read could not place on the row he picked
  python3 scripts/replies.py none <mail id>              mark such a mail as about none of his roles, as he said

/replies reads the mailbox through the Gmail connector with the query, saves the mails as a JSON
list of {"id", "date", "from", "subject", "snippet"}, and passes the file here. It refuses to run
unless [replies] says mode "read-only" with send and draft false.

The search starts the day before the last read on record (Gmail's after:YYYY/MM/DD), so each read takes only
the mail since then, however long ago that read was. With no read on record, or a record that does not read,
it looks back replies.window_days (newer_than:<days>d). Until 13 Nov every read looked back the whole window,
so a read each morning read two weeks of mail again each day.

Kinds, from the [replies] patterns, checked in this order: cancel, rejection, invite, receipt. A mail
that is none of them is a recruiter note when it names a tracked company, else other. A cancel is a
cancel, a call off, a push back, a reschedule, a postponement or a move of an interview, a call, a meeting,
a chat or a round, or a new date or time, whoever makes it. It is checked first, since the rejection words
also fit one: on a made up mail of 12 Nov, "Unfortunately, we need to cancel your interview" read as a
rejection and would have closed his room. What the patterns miss, the rule in update_for holds: no mail closes
a role they talk with him about, at REPLIED, INTERVIEW or OFFER (TALKING), and none moves an offer back. Such a
mail is listed, Home on the control page names it, and his What happened says what it was. Until 13 Nov the
guard looked for a move or cancel word, and the recheck found seven moves with none, such as "Could you do
Friday instead?", that the rejection words fit, so the rule looks at the row, not the words.
A mail is clear when exactly one tracked row matches it: the company name in the sender, subject
or snippet, and the role when the company has several rows. Clear ones are written:
  rejection  status=REJECTED, never on a role they talk with him about
  invite     status=INTERVIEW and next_action naming the mail, then /interview <company>, never on a role at OFFER
  receipt    confirmation="<date> receipt: <subject>", only when the row has none yet
A row already at that status is left alone, so a second run writes nothing new. Cancels, recruiter
notes, unclear matches and other mails are listed for him and never written. A role he ended after it went out,
CLOSED with a sent_date (ENDED, tracker.went_out), is a row a mail can be about too, since its company may write
again, as when it asks to book again the call he ended the role over. No mail writes on it, whatever
its kind (ENDED_WHY), since only his What happened brings it back, and Home names an invite, a cancel or a note on
it. A role closed before it went out is no row a mail can be about. A cancel stays unwritten on every
row, a room at INTERVIEW too, settled again on 13 Nov (C3 of T27): a cancel written from mail words can take
Prepare me off a real interview, as a mail that says another slot was cancelled, or that the call is not
cancelled, would. Home names a cancel mail on a room, and its button opens What happened with They cancelled or
moved it picked when the tracker would take it, so his one Save writes it through tracker.py outcome.

Each match with --write ends by writing logs/replies/last.json: the day, the moment (at, local time), the mails
read and the rows written. A read with no new mail is a read too, so /replies runs it on an empty list.
The check Replies from Gmail on the control page reports that day. It also appends each mail to
logs/replies/mails.jsonl, once by its id: {"id", "date", "kind", "from", "subject", "row", "wrote", "said"}, where
row is the tracker id it matched or null, wrote is the update it wrote or null, and said is the sentence that decides
the mail: the part of the snippet after its last " ... ", as /replies step 3 saves it, or the snippet itself, on one
line of at most SAID_MAX characters. The page reads it for each application's timeline, and the advice of
scripts/advice.py reads what each rejection said. A rehearsal on a tracker copy, with TRACKER_XLSX set, writes
neither file, and place on a copy writes the copy alone, never the mail log.

A mail it could not place on one row, and that is not other, also keeps maybe: the ids of up to LIKELY rows it
may be about, newest send first. They are the rows that matched when several did, else the rows whose company
name shows in the mail run together (bendingspoons), or whose first word shows in the sender or the subject. Home on the control page
asks "Which role is this?" about such a mail, with one button for each likely role. His pick is the press
mail-row, which runs place: the mail's line takes the row, the write a clear mail of its kind makes on that row
is made through tracker.py update, and the mail shows on that application's timeline. A mail placed already, or
a row no mail can be about, is refused with one line and nothing changes. A cancel he places takes the row and
writes nothing on it, and so do a rejection he places on a role they talk with him about and any mail he places on a
role he ended.

His other answer is None of these, or Not about a role of mine when the page holds none of its likely roles: the press
mail-none, which runs none. The mail's line keeps no_role, the day he said so, with no row and no write, so Home asks no
more about it, no later read offers it, and place refuses it. The advice of scripts/advice.py and the weekly read of
scripts/diagnose.py leave it out. The tracker is not touched. Until 15 Nov there was no such
answer, so a mail about none of his roles waited on Home for good (day-4 of the check of T27 session 5).

The day a query looks back from, the day a read is recorded, a mail placed and a mail set aside come from now(), the one
clock of this file, read once each time. A read that crosses midnight keeps the day of its own moment.
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import portable
import run_job
import tracker
import controls
from controls import get as control

LIVE = {"BUILT", "SENT", "REPLIED", "INTERVIEW", "OFFER", "NO RESPONSE", "REJECTED"}
KINDS = ("cancel", "rejection", "invite", "receipt")  # the order a mail's kind is checked in, cancel first
WRITES = {"rejection": "REJECTED", "invite": "INTERVIEW"}
# The roles they talk with him about: they answered him, or he has a room or an offer there. No mail closes one, whatever
# its words, and none moves an offer back. scripts/page_model.py names such a mail on Home from the same set.
TALKING = {"REPLIED", "INTERVIEW", "OFFER"}
HELD_WHY = "a mail never closes a role they talk with him about or moves an offer back, listed for him, never written"
# A role he ended after it went out: CLOSED with a sent_date (tracker.went_out). Its company may write again, as
# when it asks to book again the call he ended the role over, so a mail can be about it. No mail
# writes on it, whatever its kind: only his What happened brings it back, and Home names such a mail
# (scripts/page_model.py). A role closed before it went out is no role a mail can be about.
ENDED = "CLOSED"
ENDED_WHY = "a role he ended comes back only by his What happened, listed for him, never written"
AT = "%Y-%m-%d %H:%M:%S"  # the moment of a read, local time, as last.json keeps it
LIKELY = 4  # rows a mail it could not place keeps as maybe, for his pick on the page
SAID_MAX = 300  # characters of the sentence that decides a mail, kept on its line
# first words too common, in company names or in a sender's name, to say which company a mail is about
COMMON = {"group", "labs", "technologies", "technology", "digital", "solutions", "global", "international", "company",
          "services", "systems", "partners", "ventures", "capital", "talent", "careers", "consulting", "software", "health",
          "bank", "financial", "finance", "media", "data", "studio", "studios", "network", "holding", "holdings", "your",
          "people", "team", "jobs", "hiring", "recruitment", "recruiting", "client", "unnamed", "update", "thank", "with"}


def guard():
    mode, send, draft = control("replies.mode", str), control("replies.send", bool), control("replies.draft", bool)
    if mode != "read-only" or send or draft:
        sys.exit(f"refused: replies.py only reads. [replies] needs mode \"read-only\", send false and draft false "
                 f"(now mode {mode!r}, send {send}, draft {draft}).")


def rx(key):
    return re.compile("|".join(control(key, list)), re.I)


def patterns():
    """{kind: its compiled patterns}, for each kind of KINDS, from replies.<kind>_patterns."""
    return {k: rx(f"replies.{k}_patterns") for k in KINDS}


def since():
    """The Gmail words for how far back a read looks: after the day before the last read on record, or the window
    when no read is on record. A record that does not read is said on stderr, and the window is used."""
    try:
        r = last_read()
    except (OSError, ValueError) as e:
        print(f"The record of the last read does not read ({tracker.one_line(e, 120)}), so this read looks back "
              f"replies.window_days.", file=sys.stderr)
        r = None
    if r is None:
        return f"newer_than:{control('replies.window_days', int)}d"
    day = min(dt.date.fromisoformat(r["day"]), now().date())  # a day after today is a clock gone wrong
    return f"after:{(day - dt.timedelta(days=1)).strftime('%Y/%m/%d')}"


def cmd_query(_):
    mailbox = control("replies.mailbox", str).strip()
    if controls.unset(mailbox):  # a kit whose setup skipped the mailbox: asked once, then set
        print("No mailbox yet. Ask once which address the replies come to, set it with "
              "python3 scripts/controls.py set replies.mailbox <address>, then run query again.")
        return 1
    senders = " OR ".join(control("replies.sender_patterns", list))
    subjects = " OR ".join(f'"{s}"' for s in control("replies.subject_patterns", list))
    print(f"to:{control('replies.mailbox', str)} {since()} (from:({senders}) OR subject:({subjects}))")
    return 0


def tracked():
    """Rows a mail can be about: Pipeline and Archive rows that went out, are live or were closed by the company, and
    the roles he ended after they went out (ENDED, tracker.went_out), whose company may write again."""
    wb = tracker.load()
    out = []
    for sheet in ("Pipeline", "Archive"):
        for d in tracker.rows(wb[sheet]):
            status = str(d.get("status") or "").upper()
            if (status in LIVE or (status == ENDED and tracker.went_out(d))) and d.get("company") and d.get("id") is not None:
                out.append(d)
    return out


GENERIC = {"client", "clients", "unnamed", "confidential", "via"}


def names(company):
    """The company as written, and without a bracketed part: "Acme (Globex)" gives acme and globex too.
    A bracketed part that only describes the row, such as "(client)" or "(unnamed consultancy)", names nothing:
    on 3 Nov a recruiter's row written "Acme Talent (client)" took another firm's rejection that said "client"."""
    c = str(company)
    parts = {tracker.norm(c), tracker.norm(re.sub(r"\(.*?\)", "", c))}
    parts |= {n for n in (tracker.norm(x) for x in re.findall(r"\((.*?)\)", c)) if not GENERIC & set(n.split())}
    return {p for p in parts if len(p) >= 3}


def match_rows(mail, rows):
    text = f" {tracker.norm(' '.join(str(mail.get(k) or '') for k in ('from', 'subject', 'snippet')))} "
    hits = [d for d in rows if any(f" {n} " in text for n in names(d["company"]))]
    if len(hits) > 1:
        by_role = [d for d in hits if tracker.norm(d.get("role")) and f" {tracker.norm(d.get('role'))} " in text]
        if by_role:
            hits = by_role
    return hits


def kind_of(mail, pats):
    text = f"{mail.get('subject') or ''} {mail.get('snippet') or ''}"
    for k in KINDS:
        if pats[k].search(text):
            return k
    return None


def likely(mail, rows, hits):
    """The ids of up to LIKELY rows a mail it could not place may be about, newest send first: the rows that matched
    when several did, else each row whose company shows in the mail run together (acmerobotics), or whose first
    word shows in the sender or the subject (Acme). A bracket that describes the row names nothing."""
    if len(hits) < 2:
        joined = tracker.norm(" ".join(str(mail.get(k) or "") for k in ("from", "subject", "snippet"))).replace(" ", "")
        head = set(tracker.norm(f"{mail.get('from') or ''} {mail.get('subject') or ''}").split())

        def named(d):
            main = tracker.norm(re.sub(r"\(.*?\)", "", str(d["company"])))
            first = (main.split() or [""])[0]
            return (" " in main and len(main) >= 6 and main.replace(" ", "") in joined) or (
                len(first) >= 4 and first not in COMMON and first in head)
        hits = [d for d in rows if named(d)]
    hits = sorted(hits, key=lambda d: str(d.get("sent_date") or d.get("date_added") or ""), reverse=True)
    return [d["id"] for d in hits[:LIKELY]]


def said_of(mail):
    """The sentence that decides a mail, on one line: what /replies put after the last " ... " of the snippet, else
    the snippet itself, cut at SAID_MAX characters."""
    s = " ".join(str(mail.get("snippet") or "").split())
    s = s.rsplit(" ... ", 1)[-1].strip(" .") if " ... " in s else s
    return (s[:SAID_MAX - 3].rstrip() + "...") if len(s) > SAID_MAX else s


def judge(mail, rows, pats):
    """(kind, row or None, update dict or None, why) for one mail."""
    hits = match_rows(mail, rows)
    k = kind_of(mail, pats)
    if not k:
        return ("recruiter note" if hits else "other"), (hits[0] if len(hits) == 1 else None), None, \
            "listed for him, never answered without his words"
    if len(hits) != 1:
        return k, None, None, f"{len(hits)} tracked rows match, listed for him"
    return (k, hits[0]) + update_for(k, hits[0], mail)


def update_for(k, d, mail):
    """(update dict or None, why): the write a mail of kind k makes on row d. A rejection or an invite moves its
    status, a receipt fills confirmation once, and any other kind writes nothing. A rejection on a role at TALKING and
    an invite on a role at OFFER write nothing either: whatever the patterns miss, a mail never closes a role they talk
    with him about, and never moves his offer back to an interview. His What happened does. No mail of any kind writes
    on a role he ended (ENDED): his What happened brings it back."""
    day = str(mail.get("date") or "")[:10]
    status = str(d.get("status") or "").upper()
    if status == ENDED:
        return None, ENDED_WHY
    if (k == "rejection" and status in TALKING) or (k == "invite" and status == "OFFER"):
        return None, HELD_WHY
    if k in WRITES:
        if status == WRITES[k]:
            return None, f"already {status}"
        kv = {"status": WRITES[k]}
        if k == "invite":
            kv["next_action"] = f"answer the invite of {day}, then /interview {tracker.one_line(d['company'])}"
        return kv, ""
    if k == "cancel":  # his What happened writes They cancelled or moved it: Home opens it picked (C3 of T27, 13 Nov)
        return None, "a cancel or a move, listed for him, never written"
    if k != "receipt":
        return None, "listed for him, never answered without his words"
    if d.get("confirmation"):
        return None, "confirmation already set"
    return {"confirmation": f"{day} receipt: {tracker.one_line(mail.get('subject'), 80)}"}, ""


def cmd_match(args):
    write = "--write" in args
    files = [a for a in args if a != "--write"]
    if len(files) != 1:
        sys.exit("match needs one mails.json")
    mails = json.loads(Path(files[0]).read_text(encoding="utf-8"))
    pats = patterns()
    rows = tracked()
    counts, written, lines = {}, set(), []
    for mail in sorted(mails, key=lambda m: str(m.get("date") or "")):
        k, d, kv, why = judge(mail, rows, pats)
        lines.append({"id": str(mail.get("id") or ""), "date": str(mail.get("date") or "")[:10], "kind": k,
                      "from": tracker.one_line(mail.get("from"), 120), "subject": tracker.one_line(mail.get("subject"), 200),
                      "row": d["id"] if d else None, "wrote": kv if (write and kv) else None, "said": said_of(mail)})
        if not d and k != "other":  # his pick on the page places it
            lines[-1]["maybe"] = likely(mail, rows, match_rows(mail, rows))
        counts[k] = counts.get(k, 0) + 1
        row = f"#{d['id']} {tracker.one_line(d['company'])} | {tracker.one_line(d.get('role'))} | {d.get('status')}" if d else "no single row"
        what = " ".join(f'{a}="{b}"' for a, b in kv.items()) if kv else why
        print(f"{str(mail.get('date') or '')[:10]} {k:<14} {tracker.one_line(mail.get('from'), 40)} | "
              f"{tracker.one_line(mail.get('subject'), 70)} -> {row} -> {what}")
        if write and kv:
            tracker.cmd_update([str(d["id"])] + [f"{a}={b}" for a, b in kv.items()])
            rows = tracked()
            written.add(d["id"])
    print(f"{len(mails)} mails: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))
          + ("" if write else ". Nothing written, --write writes the clear ones."))
    if write and not os.environ.get("TRACKER_XLSX"):  # a run on a tracker copy is no read of his mail
        record(len(mails), len(written))
        keep(lines)
    return 0


def mails_path():
    return run_job.LOGS / "replies" / "mails.jsonl"


def keep(lines):
    """Append each mail of this read to logs/replies/mails.jsonl once, by its id, for the page's timeline of each
    application and the weekly diagnosis. A mail with no id is left out, since nothing could tell it apart."""
    p = mails_path()
    seen = set()
    for line in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
        try:
            seen.add(json.loads(line).get("id"))
        except (ValueError, AttributeError):
            continue
    new = []
    for m in lines:
        if m["id"] and m["id"] not in seen:
            seen.add(m["id"])
            new.append(json.dumps(m, ensure_ascii=False, default=str))
    if new:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n".join(new) + "\n")
    return len(new)


MAIL_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")  # the id a mail keeps, as the presses mail-row and mail-none check it
NO_ROLE = "no_role"  # the field of a mail's line that keeps the day he said it is about none of his roles
PLACED = "That mail is on a role already, so nothing changed."


def now():
    """The clock of this file, local time. One read gives both the day and the moment, so a read that crosses midnight
    keeps one day. Tests pin it."""
    return dt.datetime.now()


def logged(mail_id):
    """(the mail log, its lines, the place of this mail's line, that line read), or exit with one line when the mail
    is not in the log."""
    p = mails_path()
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    at, m = next(((n, x) for n, x in ((n, _json(line)) for n, line in enumerate(lines))
                  if isinstance(x, dict) and str(x.get("id")) == mail_id), (None, None))
    if m is None:
        sys.exit("That mail is not in the mail log, so nothing changed.")
    return p, lines, at, m


def rewrite(p, lines):
    """The mail log written again whole, through a file beside it moved into place, so no reader meets half of it."""
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def day_of(m):
    """The words of a mail's day for the line a command ends on: of 24 Oct, or you picked when its date does not read."""
    try:
        return "of " + portable.day(dt.date.fromisoformat(str(m.get("date") or "")[:10]))
    except ValueError:
        return "you picked"


def cmd_place(args):
    """Log one mail the read could not place, on the row he chose on the page: the row's timeline takes it, and
    the write a clear mail of its kind makes is made on that row."""
    if len(args) != 2 or not MAIL_ID.fullmatch(args[0]) or not args[1].isdigit():
        sys.exit("place needs a mail id and a row id")
    mail_id, rid = args
    p, lines, at, m = logged(mail_id)
    d = next((r for r in tracked() if str(r["id"]) == rid), None)
    if m.get("row") not in (None, ""):
        sys.exit(PLACED)
    if m.get(NO_ROLE):  # his None of these ran first, so a pick from a page built before it changes nothing
        sys.exit("You said that mail is about none of your roles, so nothing changed.")
    if d is None:
        sys.exit("That role is not one a mail can be about, so nothing changed.")
    kv, _ = update_for(m.get("kind"), d, m)
    if kv:
        tracker.cmd_update([rid] + [f"{a}={b}" for a, b in kv.items()])
    moved = f", and it moved to {kv['status'].title()}" if kv and kv.get("status") else ""
    if os.environ.get("TRACKER_XLSX"):  # a run on a tracker copy is a rehearsal: the mail log stays as it was, as in match
        print(f"On the tracker copy, the mail is on {tracker.one_line(d['company'], 80)}{moved}. The mail log is as it was.")
        return 0
    m.update(row=d["id"], wrote=kv, placed=now().date().isoformat())
    lines[at] = json.dumps(m, ensure_ascii=False, default=str)
    rewrite(p, lines)
    print(f"The mail {day_of(m)} is on {tracker.one_line(d['company'], 80)} now{moved}.")
    return 0


def cmd_none(args):
    """Mark one mail the read could not place as about none of his roles, as he said on the page: its line keeps the
    day in no_role, with no row and no write, so Home asks no more about it. The tracker is not touched."""
    if len(args) != 1 or not MAIL_ID.fullmatch(args[0]):
        sys.exit("none needs a mail id")
    p, lines, at, m = logged(args[0])
    if m.get("row") not in (None, ""):
        sys.exit(PLACED)
    if m.get(NO_ROLE):  # a second press of the same answer finds it said
        print("You said that mail is about none of your roles already, so nothing changed.")
        return 0
    if os.environ.get("TRACKER_XLSX"):  # a run on a tracker copy is a rehearsal: the mail log stays as it was, as in place
        print("On the tracker copy, nothing is written. The mail log is as it was.")
        return 0
    m[NO_ROLE] = now().date().isoformat()
    lines[at] = json.dumps(m, ensure_ascii=False, default=str)
    rewrite(p, lines)
    print(f"The mail {day_of(m)} is about none of your roles now, so Home asks no more about it.")
    return 0


def _json(line):
    try:
        return json.loads(line)
    except ValueError:
        return None


def record_path():
    return run_job.LOGS / "replies" / "last.json"


def record(mails, rows):
    """The record of this read: today, the moment it ran, the mails read and the rows written."""
    p = record_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    t = now()
    p.write_text(json.dumps({"day": t.date().isoformat(), "at": t.strftime(AT), "mails": mails, "rows": rows}),
                 encoding="utf-8")


def last_read():
    """The record of the last read, {day, mails, rows, at, at_kept}, or None when no read is on record. at is the
    moment it ran, local time, and a record written before 13 Nov, with no at, counts as its day at 00:00. at_kept says
    whether the record held its at, so a page names a time only when one was written. One that does not read raises
    ValueError."""
    try:
        d = json.loads(record_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    try:
        ok = dt.date.fromisoformat(d["day"]) and all(type(d[k]) is int and d[k] >= 0 for k in ("mails", "rows"))
        ok = ok and ("at" not in d or (isinstance(d["at"], str) and bool(dt.datetime.strptime(d["at"], AT))))
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise ValueError(f"it holds no day, moment, mails read and rows written: {tracker.one_line(d, 80)}")
    return {"day": d["day"], "mails": d["mails"], "rows": d["rows"], "at": d.get("at") or f"{d['day']} 00:00:00",
            "at_kept": bool(d.get("at"))}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmds = {"query": cmd_query, "match": cmd_match, "place": cmd_place, "none": cmd_none}
    if not argv or argv[0] not in cmds:
        print(__doc__)
        return 2
    guard()
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
