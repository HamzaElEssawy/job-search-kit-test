#!/usr/bin/env python3
"""The roles side of the new control page's data: what the screens draw of the roles, and what the store layer needs.

A library. scripts/control_page.py imports it inside build_new() only, so its apply commands never load it.
build(data) takes the model that control_page.build() returns and gives {'pd': {...}, 'live': {...}, 'old': {...}}. pd
is what the screens draw. live is what the store layer needs to write a true document and to say a true line. old is the
rest of each row of Set aside and Ended (older(), below), which control_page.page_new writes to roles_old.json beside the
page.
scripts/page_system.py gives the system side in the same shape. build_new() merges the two and stops when both
write one key.

It reads the model, config files and helper functions of the collectors. It never reads a built page, git,
tasks/ or network/, it never cuts a fact out of a sentence, and it reads no file when it is imported: the model's
own modules are imported inside the functions that need them.

The keys of pd this module writes, 14 of the 22 (PD_KEYS), each with the function that fills it:

    as_of               stamp()     the minute of the build, as he reads it
    roles               rows()      one short row for each role, keyed by its id
    regions             regions()   the regions that hold a role, in the order of config/page_words.toml
    n, side             counts()    every count of the lists, and the counts on each side list
    order               order()     the lists of ids, in the model's order
    header              header()    the next interview with a day ahead, and the line when nothing waits on him
    home                home()      Home's lists, below
    sets                sets()      {card id: {name, ids, card}}: the roles of each advice card that builds a set,
                                    named by the card's title
    advice              advice()    {made, cards, topics, chips, done, hiddenForGood, asideNamed}, from ui.advice
    interviews          interviews() {open, past, training, cancelled}, below
    reply               reply()     the first reply that waits on him, or {}
    checks, takes       checks(), takes()   below

They are of the inner shape the fixture of tests/page_harness.py holds, which page_harness.types_differ holds at
every depth. A field no record feeds is not written. No field of its own holds an hour or a zone: a day is a day
(when, next and the header's day). His own sentence on a room is kept whole, as all free text is (the plain steps
cut no fact, ruling 3 of archive/tasks/T22/real/carry.md), so a line he wrote, such as the round on record, may name an hour.

    header    {interview: {id, co, day, said} or None, none}. said is his own sentence on the room, or the round on
              record, as the model picks it (homeSub). none is the line when nothing waits on him. The page counts what
              waits from pd itself (core.js headLines), and head_line() says that sentence the same way, for the closing
              line control_page.py build prints.
    home      steps: one list, in this order: on a page with no role yet, the first step (kind start: add a first role,
              its button the way to Add or ask, and Find roles now beside it), each interview (its button the model's
              next step, roomNext, with its action, and when {day}: the day ahead, else the day of the round its
              Debrief names, debrief_day(),
              else no when), each mail held on a role they talk with him about, a cancel, a move or what may be a no,
              or on a role he ended after it went out, an invite, a cancel or a note that may bring it back
              (ui.home.held, on a role the page holds, with mail, the mail's kind, subject, its subject with no
              address when it has one, and the button Open the role. A
              cancel the tracker would take on a room, and an invite on a role he ended, have the button What
              happened, with pick, the answer the model picks, and pickLabel, its label), each reply that waits on him (Draft my answer), the open decision (its question and its two
              answers), each mail to place (Which role is this?), the built roles ready to send that no hold keeps
              (Open To send), the roles to decide (Go through, with its filters), the roles to build (Pick roles, with
              its filters and the model's first picks), and each setup step (Set it up for me when the card makes a
              timer, else I did it). advice {made, all, show, hidden}: the cards Home shows, as ui.advice.home gives
              them. toPlace: the mails of live.mails as {id, from, subject, day, line, likely, said}, said the mail's own
              sentence that decides it (map_work.unplaced), so the page shows it once under the line. cameBack: the presses
              that came back in the last 14 days, one line for each action, counted on the whole ledger
              (map_work.ledger), since the model's work.recent holds only its last 20 entries. fresh: the last day of
              each agent that has a job, and which are late. lastSent {day, names}: the latest send day and its
              companies. ruling: the open decision {id, question, answers} or None. notDone and notProven: Not done
              yet and Not proven yet under Claude's work (B2 of T27), as page_system.not_done and not_proven give them:
              [{key, kind, title, line, from, button, act, args, agent, running}] and [{what, proves, part, partName,
              agent, card, task}]. The typed lines of the preview, waitingLine, rest and cameBackNote, are not written.
    interviews  open: each room, then the rooms gone quiet, {id, co, role, place, tag, when {day}, line, said, logged,
              rounds, main, action, more, moreActions, coach, words, off, cancel, cancelRound, cancelAt, cancelKeeps}.
              Each round is {day, said, by}, and a round they cancelled or moved also has cancelled {day, said}: the day
              he said so and his words (C2 of T27). The room's next step leaves it out then, as the model does. off is
              true when the build reads the room as left with no round on once they cancelled or moved one, so the page
              never works that out from the order of the rounds. cancel is true when the tracker would take They
              cancelled or moved it on the room today, the one place the page offers that answer. cancelRound is the
              place in the rounds cell of the round the page shows as next, which the press of that answer names, and
              cancelAt its place in rounds, where the card marks it, each a number or null. cancelKeeps is true when a
              round stays on once it is marked, so the page keeps the room on until the next build. cancelled is
              [cancelled] of config/page_words.toml, the lines of a cancelled room the page writes the moment he saves
              the answer, the same ones the model wrote on the build. main and action are the model's next step
              (roomNext), more its other steps (roomMore), so Prepare me shows while a day is ahead or today and
              Debrief once it is gone. past as the model has it, with its outcome through went(): the plain steps
              and the two pairs written for it, Passed to and Passed. (ruling 26). training {url, label} or None.
    reply     {id, co, role, repliedOn, mails, note, contact, chips, wrote}. contact is the tracker's contact_person
              cell and nothing when that is empty. note is the line on record about the reply.

Two of these have their inner shape fixed already, since the screens and the fixture read it:

    takes     {stage: [label]} for sent, noresponse, replied, interview and rejected: the labels of [outcomes] in
              config/page_words.toml, in the order ui.whatFits lists the outcomes for that stage's status (SENT,
              NO RESPONSE, REPLIED, INTERVIEW, REJECTED). A label is a sentence, never a table. The value a press
              sends is the one at the same place in live.whatFits. A first day holds the same takes, since
              ui.whatFits is the model's own table and holds no row.
    checks    {id: {line, scores: [sentence]}} for each record with a panel line or a reviewer line on record. A
              role with neither is left out, so the model's line for a role with no check is not shown as one.
              scores are the sentences of the model's panel line (checks.panel) that each score one file: a
              sentence that starts with a name of scripts/panel.py ARTIFACT and a colon, whole, in the order the
              line holds them. line is the rest of the panel line and then the reviewer's line (checks.reviewer),
              each sentence whole. A sentence is parted from the next at its end and nowhere else, no number is
              read out of one, and every sentence of the two lines is in line or in scores. So splitting cuts no
              fact out of a sentence. A panel line with no sentence headed by a file's name goes into line whole,
              with scores [].

The keys of live this module writes, 8 (LIVE_KEYS):

    built               data['as_of'] unchanged, YYYY-MM-DD HH:MM. Every press carries it, and the runner
                        compares its first ten characters with the day of a row's last change.
    title, files        the page's title, which core.js puts on the tab, and the names of the files beside it
    advice              {open, aside}: the ids of the open advice cards and of the ones he set aside
    hold                {id: line} for each role map_work.held keeps off Build and off the send list
    mails               [{id, from, subject, day, line, rows}]: each mail to place, with the roles it may belong to.
                        The store names a press of Which role is this? by the sender of its mail.
    whatFits            ui.whatFits unchanged
    dateText            ui.dateText unchanged: the pattern of a date in his words (page_model.DATE_TEXT). The store
                        reads it for a room whose round he added this sitting names a day, which shows no step until
                        the next build reads that day, as the old page's DATED had it.

Every key of pd and live is read by a source of scripts/page (ruling 29 of archive/tasks/T22/real/carry.md, and
tests/test_page_source.py EveryKey). Three that none read are not written: PD.built (the stamp as {day, at}), and
PD.livePage and live.url (the link of his page).

A row of roles (ROW_FIELDS). The id is the key and is not in the row. A field with nothing in it is left out, and
the page reads a missing field as empty. The company, the role and the place are the tracker's and are never
changed. Every sentence (sub, why, lang) has been through page_words.reword with those three names kept.

    co, role, place   as the model's short row holds them
    stage             decide, build, send, sent, replied, interview, scouted, stale, rejected, noresponse or closed
    status            the tracker status in capitals, which a press sends as saw. A found role has none.
    v                 clean, honest, stretch or pass. Left out when nobody judged it.
    fit, fitN         the fit as the record has it, and the number when the fit is one
    send              before a send: claude, you, step or unknown, from how the role goes in. After it: claude
                      or you, by the model's own rule for who sent it. Left out when that is not on record.
    why               on a role to build, Gap: and the first sentence of its gap. On a role Claude would pass,
                      the first sentence of the judge's reason.
    region            the region of its place, from config/page_words.toml. Other when no line fits.
    found, sent       ISO days
    flag              Gambling, Crypto or Investing, the label of [flags] in config/page_words.toml
    gambling          true only while his switch says ask, so the page asks before it builds this one
    sub               the line under the row, which is the model's listSub
    chunk             the number of the apps file that holds its record
    site              the job site's name, by the steps of page_model.mode_of: the tracker's ats cell when it names
                      a site the model knows, else the apply or posting link. Left out for an address to write
                      to, a LinkedIn listing and a site no rule knows.
    lang              the language a posting requires, as the model says it
    on                you, them or quiet on a reply or an interview
    next              {day} on an interview with a day ahead. No hour and no zone: no field of its own holds one.
    whatOff           the answers of What happened its status takes (live.whatFits) and the row does not, as the
                      model's whatOff gives them: REPLIED and INTERVIEW on a role closed before it went out
    old               true on a row of Set aside or Ended (OLDER), which the page carries with the fields of KEEP alone:
                      every count, search, press and What happened reads those. The rest of the row is in roles_old.json
                      beside the page, which the page fetches once, when a list, a row or a record needs it (i20). rows()
                      gives every row whole, and build() cuts them last, so the counts, the regions and Home read them whole

Not written, since no record holds it as a field: move (the sentence the preview typed on a reply), the hour and
the zone of an interview, the reply's next steps (next: no field holds one apart from the line on record, which
is note), a room's prep text (prep: the record carries it) and an advice card's tag (tag: no field of a card gives
one). The fixture holds none of them, and a screen reads a missing field as empty.

The lines of a role's mails are their own words: the sender and the subject of a mail to place, and of a reply's
mails, go through the plain steps only, as his and Claude's free text does (ruling 3 of archive/tasks/T22/real/carry.md).
A runner's line (What came back, what came of an advice card) is in the new words, with the company, the role
and the place of every role kept whole (ruling 2).

The size lines. build() prints one line once the whole inline data passes WARN_AT, 90 percent of INLINE_LINE: The
page data is at 90 percent of its line. More of it can load when asked, as the older roles do. The whole is this half and the system half,
which control_page.build_new merges after this one, so whole_size() builds the system half once more to measure
it (page_system.build writes nothing, and took 0.02 seconds on his 904 roles on 11 Nov). tests/test_real_page.py
measures the built page, prints it and fails over the line. The code of the page has its line too, CODE_LINE:
build_new prints CODE_WARN once the code passes CODE_WARN_AT, 90 percent of it, measured by code_size() as that test
measures it, which fails over the line.
"""
import datetime as dt
import json
import re
import sys
import types

PD_KEYS = ("as_of", "header", "n", "roles", "order", "sets", "side", "regions", "home", "interviews", "reply",
           "advice", "checks", "takes")
LIVE_KEYS = ("built", "title", "files", "advice", "hold", "mails", "whatFits", "dateText")
ROW_FIELDS = ("co", "role", "place", "stage", "status", "v", "fit", "fitN", "send", "why", "region", "found", "sent",
              "flag", "gambling", "sub", "chunk", "site", "lang", "on", "next", "whatOff", "old")
OLDER = ("scouted", "stale", "rejected", "noresponse", "closed")  # the stages of Set aside and Ended, whose rows load when asked
# what a row of OLDER keeps in the page: the names (search, Home, the picks), the stage and status (the counts, the lists and
# every press), the record's chunk, What happened (whatOff), and the three a build guard reads (flag, gambling, lang)
KEEP = ("co", "role", "place", "stage", "status", "flag", "gambling", "chunk", "lang", "whatOff")
VERDICT = {"clean": "clean", "honest stretch": "honest", "stretch": "stretch", "pass": "pass"}
SENDS = {"chrome": "claude", "chrome-step": "step", "you": "you", "email": "you", "check": "unknown"}
BEFORE_SEND = ("decide", "build", "send", "scouted", "stale")  # the stages of a role that has not gone out
WENT_OUT = ("sent", "replied", "interview", "rejected", "noresponse")  # the stages of a role that went out
STAGE_LISTS = ("decide", "build", "send", "sent", "replied", "interview", "scouted", "stale", "rejected", "noresponse", "closed")
AS_OF = re.compile(r"(\d{4})-(\d{2})-(\d{2}) ((?:[01]\d|2[0-3]):[0-5]\d)")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SHORT = ("e.g", "i.e", "incl", "approx", "vs", "min")  # a stop after one of these ends no sentence


def _empty(v):
    """A field with nothing in it, which a row leaves out. The number 0 is not empty: the first apps file is 0."""
    return v is None or v is False or v == "" or v == [] or v == {}


def _today(data):
    """The day of the build, from data['as_of'], so a date in a sentence leaves its year out the way the page does."""
    m = AS_OF.fullmatch(str(data.get("as_of") or ""))
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else dt.date.today()
    except ValueError:
        return dt.date.today()


def _first(text):
    """The first sentence of a line, whole. A stop inside e.g. or i.e. ends none."""
    s = " ".join(str(text or "").split())
    hold = re.sub(r"\b(" + "|".join(re.escape(w) for w in SHORT) + r")\.", lambda m: m.group(1) + "\u0001", s)
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"\u201c(\[])", hold, maxsplit=1)[0]
    return first.replace("\u0001", ".").strip()


def _stop(text):
    s = str(text or "").rstrip()
    return s if not s or s[-1] in ".!?\u2026" else s + "."


def _why(stage, verdict, gap):
    """The reason on a row, from the record's gap: on a role to build, and on a role Claude would pass."""
    gap = str(gap or "").strip()
    if not gap or not (stage == "build" or (stage == "decide" and verdict == "pass")):
        return ""
    if "Gap:" in gap:
        gap = gap.split("Gap:", 1)[1].strip()  # the tracker keeps the gap alone or the judge's whole line
    line = _stop(_first(gap))
    if not line:
        return ""
    return f"Gap: {line}" if stage == "build" else line[:1].upper() + line[1:]


def _sites(pm):
    """The job sites the model knows by name, without the LinkedIn listing, which is no site to apply on."""
    return ({name for _, _, name in pm.ats.HOST_RULES} | set(pm.STEP_ATS)) - {pm.ats.LINKEDIN}


def _site(pm, f, sites):
    """The job site's name by the model's one rule, page_model.site_of, which mode_of reads too (ruling 4 of
    archive/tasks/T22/real/carry.md). None for an address to write to, a LinkedIn listing or a site no rule knows."""
    name = pm.site_of(f)
    return pm.ats_name(name) if name in sites else None


def tidy(name):
    """A company, a role or a place from the tracker as the page shows it (ruling 2 of carry.md): a semicolon, a long
    or a short dash and a double hyphen inside it read as a comma, as the preview's tidy() did. No word changes."""
    s = str(name or "")
    s = re.sub(r"\s*(?:[—–]|--)\s*", ", ", s)
    return re.sub(r"\s*;\s*", ", ", s).strip()


def _as_shown(text, names):
    """The text with each name of the tracker that it holds as the tracker writes it put as the page shows it, so the
    name is kept whole by its tidied form and no step reads its semicolon as the end of a sentence."""
    text = str(text or "")
    for raw in sorted({str(n) for n in names if n and tidy(n) != str(n)}, key=len, reverse=True):
        text = text.replace(raw, tidy(raw))
    return text


def plain(text, keep=(), today=None):
    """Free text about a role, his or Claude's, as the page shows it (ruling 3 of carry.md): the steps of
    page_words.reword for dates, dashes, codes and paths, and never its word pairs, so a gap that says no room to
    show it stays as written. The names in keep are kept whole. page_words.plain is the one rule, and this hands
    the text to it."""
    import page_words as pw
    return pw.plain(text, keep=keep, today=today)


def _speakers(names, today):
    """(words, free): two functions that put a text as the page shows it, with these tracker names kept whole as
    tidy() shows them. words is for a line the model writes about the page and its buttons, in the new words. free is
    for his and Claude's free text about a role, through the plain steps only."""
    import page_words as pw
    shown = tuple(tidy(n) for n in names if n)
    words = lambda text: pw.reword(_as_shown(text, names), keep=shown, today=today) if text else ""
    free = lambda text: plain(_as_shown(text, names), keep=shown, today=today) if text else ""
    return words, free


def rows(data):
    """PD.roles: one short row for each role of the model's short rows (ui.apps), keyed by its id, as the head of this
    file lists the fields."""
    import map_work
    import page_model as pm
    import page_words as pw
    ui = data.get("ui") or {}
    apps = ui.get("apps") or {}
    if not apps:
        return {}
    chunk_of = ui.get("chunkOf") or {}
    details = {str(i): det for chunk in (data.get("details") or {}).values() for i, det in chunk.items()}
    today = _today(data)
    flags = pw.table("flags")
    sites = _sites(pm)
    ledger = map_work.ledger()
    who = types.SimpleNamespace(  # what page_model.Rows.sender reads of its rows: the model's one rule for who sent a role
        owner=pm.owner_names(), batch=pm.batch_sends(),
        marked={str(r) for e in ledger if e.get("action") == "mark-sent" and e.get("status") == "done" for r in (e.get("rows") or [])})
    out = {}
    for i, a in apps.items():
        i = str(i)
        det = details.get(i) or {}
        f = det.get("fields") or {}
        radar = det.get("sheet") == "Radar"
        stage = a.get("stage", "")
        raw = (a.get("company", ""), a.get("role", ""), a.get("place", ""))
        co, role, place = (tidy(n) for n in raw)
        say, free = _speakers(raw, today)
        verdict = VERDICT.get(a.get("verdict"))
        fit = str(a.get("fit") or "")
        found = pm.iso(f.get("date_found") if radar else f.get("date_added"))
        sent = pm.iso(f.get("sent_date"))
        if stage in BEFORE_SEND:
            send = SENDS.get(a.get("mode") or "check", "unknown")
        else:
            send = pm.Rows.sender(who, i, f) if sent else None
        sector = "gambling" if map_work.is_gambling(f) else map_work.values_flag(f)
        row = {
            "co": co, "role": role, "place": place, "stage": stage, "status": a.get("status", ""),
            "v": verdict, "fit": fit, "fitN": int(fit) if fit.isdigit() else None,
            "send": send, "why": free(_why(stage, verdict, det.get("gap"))),
            "region": pw.region(raw[2]),
            "found": found.isoformat() if found else "", "sent": sent.isoformat() if sent else "",
            "flag": flags.get(sector, "") if sector else "", "gambling": bool(a.get("gambling")),
            "sub": say(a.get("listSub")), "chunk": chunk_of.get(i),
            "site": _site(pm, f, sites), "lang": free(a.get("language")),
        }
        if stage == "interview":
            row["on"] = "quiet" if a.get("quiet") else "you" if a.get("next") else "them"
            if a.get("next"):
                row["next"] = {"day": a["next"]}
        elif stage == "replied":
            row["on"] = "them" if a.get("theirs") else "you"
        row["whatOff"] = [str(w) for w in a.get("whatOff") or []]
        out[i] = {k: v for k, v in row.items() if not _empty(v)}
    return out


def older(roles):
    """(PD.roles with each row of OLDER cut to KEEP and marked old, {id: the rest of that row}), the rest being what
    roles_old.json holds beside the page. A row of the other lists stays whole. Nothing is lost: the two make the row."""
    page, rest = {}, {}
    for i, r in roles.items():
        if r.get("stage") not in OLDER:
            page[i] = r
            continue
        page[i] = dict({k: v for k, v in r.items() if k in KEEP}, old=True)
        more = {k: v for k, v in r.items() if k not in KEEP}
        if more:
            rest[i] = more
    return page, rest


def regions(roles):
    """PD.regions: the regions that hold a role, in the order config/page_words.toml lists them, Other last."""
    import page_words as pw
    held = {r.get("region") for r in roles.values()}
    return [name for name in pw.regions() if name in held]


def order(data):
    """PD.order: the model's lists of ids by stage, and all, each in the model's own order. Moving is not a list
    here: the roles it holds are in replied and in interview, each once."""
    o = (data.get("ui") or {}).get("order") or {}
    return {s: [str(i) for i in o.get(s) or []] for s in STAGE_LISTS + ("all",)}


def counts(data, roles=None):
    """(PD.n, PD.side). The count of each list is the model's own (ui.counts). What a list splits into is counted on
    the rows, by the same tests core.js moves a count with when he presses."""
    roles = rows(data) if roles is None else roles
    c = (data.get("ui") or {}).get("counts") or {}
    at = lambda stage: int(c.get(stage) or 0)
    has = lambda stage, **want: sum(1 for r in roles.values()
                                    if r.get("stage") == stage and all(r.get(k) == v for k, v in want.items()))
    n = {
        "decide": at("decide"), "notJudged": has("decide", v=None), "wouldPass": has("decide", v="pass"),
        "build": at("build"), "clean": has("build", v="clean"), "honest": has("build", v="honest"),
        "stretch": has("build", v="stretch"),
        "canSend": has("build", send="claude"), "youSend": has("build", send="you"), "unknown": has("build", send="unknown"),
        "send": at("send"),
        "waiting": at("sent"), "sentByClaude": has("sent", send="claude"), "sentByYou": has("sent", send="you"),
        "sentNotOnRecord": has("sent", send=None),
        "replies": at("replied"), "replyToAnswer": has("replied", on="you"), "replyOnThem": has("replied", on="them"),
        "interviews": at("interview"), "interviewComing": has("interview", on="you"),
        "interviewWaiting": has("interview", on="them"), "interviewQuiet": has("interview", on="quiet"),
        "heard": at("replied") + at("interview"),
        "beforeBuild": at("scouted"), "old": at("stale"), "aside": at("scouted") + at("stale"),
        "rejected": at("rejected"), "noResponse": at("noresponse"), "closed": at("closed"),
        "ended": at("rejected") + at("noresponse") + at("closed"),
        "all": at("all"),
        "sentAll": sum(at(s) for s in WENT_OUT),
    }
    # the facts to fill in: the open items of the profile that profile.json carries, so the header and Home count them
    # before that file is fetched
    profile = data.get("profile") if isinstance(data.get("profile"), dict) else {}
    facts = profile["open"].get("items") if isinstance(profile.get("open"), dict) else None
    side = {
        "applications": {k: n[k] for k in ("decide", "build", "send", "waiting", "heard", "aside", "ended", "all")},
        "interviews": {"open": n["interviews"]},
        "profile": {"questions": len(facts) if isinstance(facts, list) else 0}, "insights": {}, "settings": {},
    }
    return n, side


def stamp(data):
    """PD.as_of: the minute of the build as he reads it, 9 Nov 21:34. It stops the build when data['as_of'] is not
    YYYY-MM-DD HH:MM, since every press carries that text as built (live.built) and the runner reads its first ten
    characters as a day. The stamp as {day, at} (PD.built) is not written: no source of the page read it (ruling 29)."""
    text = data.get("as_of")
    m = AS_OF.fullmatch(text) if isinstance(text, str) else None
    try:
        day = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    except ValueError:
        day = None
    if not day:
        raise SystemExit(f"the page data needs as_of as YYYY-MM-DD HH:MM, and the model holds {text!r}.")
    return f"{day.day} {MONTHS[day.month - 1]} {m.group(4)}"


# ---------- what the model holds, read the same way by every part below ----------

def _details(data):
    """{id: the full record} of every role, out of the model's chunks."""
    return {str(i): det for chunk in (data.get("details") or {}).values() for i, det in chunk.items()}


def _raw(a):
    """The company, the role and the place of a short row, as the tracker holds them."""
    return (a.get("company", ""), a.get("role", ""), a.get("place", ""))


def _all_names(data):
    """The company, the role and the place of every role of the model, as the tracker holds them, each once: the
    names a line about more than one role may hold, which ruling 2 keeps whole."""
    return sorted({n for a in ((data.get("ui") or {}).get("apps") or {}).values() for n in _raw(a) if n})


def _n(k, one, many=None):
    return f"{k} {one if k == 1 else (many or one + 's')}"


def _sentences(text):
    """The sentences of a line, each whole, parted at a sentence's end and nowhere else, as _first() parts the
    first one. No number is read out of one."""
    s = " ".join(str(text or "").split())
    if not s:
        return []
    hold = re.sub(r"\b(" + "|".join(re.escape(w) for w in SHORT) + r")\.", lambda m: m.group(1) + "\u0001", s)
    return [x.replace("\u0001", ".").strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(\[])", hold) if x.strip()]


def _agents():
    """(the agent and the place of each button, {action: {agent, tab, section}}, and {job: agent}) from
    config/agents.toml, read by page_system.agents_file, its one reader."""
    import page_system
    f = page_system.agents_file()
    place = {b["action"]: {"agent": a["id"], "tab": b["tab"], "section": b["section"]} for a in f["agents"] for b in a["buttons"]}
    return place, {a["job"]: a["id"] for a in f["agents"] if a["job"]}


# ---------- header and Home ----------

GOES = {"send": ("applications", "send"), "decide": ("applications", "decide"), "build": ("applications", "build"),
        "setup": ("settings", "setup")}
FILTERS = {"decide": (("notJudged", "Not judged"), ("wouldPass", "Claude would pass")),
           "build": (("clean", "Clean"), ("honest", "Honest stretch"), ("stretch", "Stretch"))}
NOTHING_WAITS = "Nothing waits on you."
# Home's first step on a page with no role yet (K4 of T27 session 5: a new page gave no first step)
START_LINE = "Add your first role: paste a job link in Add or ask, or press Find roles now."
RESULTS = ("done", "failed", "refused", "cut")  # the states of a press that came back
BACK_DAYS = 14  # the days What came back reaches back when the model names none


def header(data):
    """PD.header: the next interview with a day ahead, {id, co, day, said}, where said is his own sentence on it
    or the round on record as the model picks it (homeSub), else None, and none, the line when nothing waits on him.
    It holds no count: the page counts what waits from pd (core.js headLines), and head_line() says it the same way."""
    ui = data.get("ui") or {}
    apps = ui.get("apps") or {}
    today = _today(data)
    rooms = [str(i) for i in ((ui.get("interviews") or {}).get("rooms") or []) if str(i) in apps]
    ahead = sorted((apps[i]["next"], k, i) for k, i in enumerate(rooms) if apps[i].get("next"))
    iv = None
    if ahead:
        i = ahead[0][2]
        a = apps[i]
        _, free = _speakers(_raw(a), today)
        iv = {"id": i, "co": tidy(a.get("company")), "day": a["next"], "said": free(a.get("homeSub"))}
    return {"interview": iv, "none": NOTHING_WAITS}


# Home's head line as the page says it: what waits on him, the most urgent first, and the most it names before "and more"
HEAD_ORDER = ("debrief", "mail", "reply", "call", "decide", "questions")  # HEAD_ORDER of core.js, held equal by tests/test_page_build.py
HEAD_MOST = 3  # HEAD_MOST of core.js
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")  # a day's name as P.weekday says it, by date.weekday()
NO_DAY = re.compile(r"\s*(?:on )?\{day\}")  # the day of a cancelled line, with the word on before it, when none is on record


def _arr(v):
    return v if isinstance(v, list) else []


def _obj(v):
    return v if isinstance(v, dict) else {}


def _count(v):
    """A count of pd as the page's P.n reads one: a number, never below 0. Anything else is 0."""
    return max(0, v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _iso_day(iso):
    """The day an ISO date begins with, as the page's parseDay reads it, else None."""
    s = str(iso or "")
    if len(s) < 10 or s[4] != "-" or s[7] != "-" or not (s[:4] + s[5:7] + s[8:10]).isdigit():
        return None
    try:
        return dt.date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _near(iso, day):
    """P.near, said on day: today, tomorrow, or on and the day, as on Fri 6 Nov."""
    d = _iso_day(iso)
    if d is None:
        return ""
    ahead = (d - day).days
    return "today" if ahead == 0 else "tomorrow" if ahead == 1 else f"on {WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def _room_off(pd, rid, room):
    """P.roomOff at rest: the line of a room the build read as left with no round on once they cancelled or moved one
    (room.off), while its role is at the interview stage. Its own line, else the cancelled line of pd with no day. ''
    for any other room."""
    if not rid or not room.get("off") or _obj(_obj(pd.get("roles")).get(rid)).get("stage") != "interview":
        return ""
    return str(room.get("line") or "") or NO_DAY.sub("", str(_obj(_obj(pd.get("interviews")).get("cancelled")).get("line") or ""))


def _room_step(iso, given, day):
    """P.roomStep at rest: prep while the round is ahead, debrief from the day after it, and on its own day the step the
    build gave when it is one of the two, else prep. A day that does not read keeps the step the build gave, or none."""
    built = given if given in ("prep", "debrief") else ""
    d = _iso_day(iso)
    if d is None:
        return built
    if d < day:
        return "debrief"
    return (built or "prep") if d == day else "prep"


def head_line(pd, day):
    """Home's head line: the sentence the page's header says at rest on day (core.js headLines, from P.waits), which
    the closing line of control_page.py build carries. Line one is the interview coming up, as "Interview with Dune
    Logistics on Fri 6 Nov.", or today or tomorrow. Once its day has gone by, its round asks 1 debrief instead. Then
    "Waiting on you: " and three at most of HEAD_ORDER, the mails of Home among them, the most urgent first, with "and more" after them when it
    leaves any out, else the header's none line. It reads pd alone, as the page does, and no press or answer in the
    page's database, which no build reads. So the page says less once a role holds a press that waits for Claude or
    a decision holds his answer there. tests/test_page_home.py holds it equal to the page's own sentence in Chrome.
    day is a date, or the build's stamp, as_of, which is read for its day."""
    pd = _obj(pd)
    if isinstance(day, str):
        day = _iso_day(day) or dt.date.today()
    elif isinstance(day, dt.datetime):
        day = day.date()
    header, n, roles = _obj(pd.get("header")), _obj(pd.get("n")), _obj(pd.get("roles"))
    said, one = {}, ""
    iv = header.get("interview")
    if isinstance(iv, dict) and iv.get("day") and iv.get("co"):
        rid = "" if iv.get("id") is None else str(iv["id"])
        room = next((x for x in _arr(_obj(pd.get("interviews")).get("open")) if isinstance(x, dict) and str(x.get("id")) == rid), {})
        if not _room_off(pd, rid, room):
            if _room_step(iv["day"], str(room.get("action") or "") or "prep", day) == "prep":
                one = f"Interview with {iv['co']} {_near(iv['day'], day)}."
            else:
                said["debrief"] = "1 debrief"
    # the mail steps of Home at rest, as P.mailOpen reads them with no press: a held mail on a role the page holds, and each mail to place
    steps = [s for s in _arr(_obj(pd.get("home")).get("steps")) if isinstance(s, dict)]
    mails = sum(1 for s in steps if s.get("kind") == "mail" or (s.get("kind") == "heldmail" and isinstance(roles.get(str(s.get("id"))), dict)))
    if mails:
        said["mail"] = _n(mails, "mail")
    replied = [roles[i] for i in map(str, _arr(_obj(pd.get("order")).get("replied"))) if isinstance(roles.get(i), dict)]
    replies = sum(r.get("on") == "you" for r in replied) if any(r.get("on") for r in replied) else _count(n.get("replyToAnswer"))
    if replies:
        said["reply"] = _n(replies, "reply", "replies")
    asks = pd.get("questions")
    calls = ([q for q in asks if isinstance(q, dict) and q.get("id") is not None and q.get("question") and not (q.get("his") or q.get("said"))]
             if isinstance(asks, list) else
             [x for x in _arr(_obj(_obj(pd.get("settings")).get("decisions")).get("open")) if isinstance(x, dict) and x.get("id") is not None])
    if calls:
        said["call"] = _n(len(calls), "decision")
    if _count(n.get("decide")):
        said["decide"] = _n(_count(n.get("decide")), "role") + " to decide"
    items = _arr(_obj(_obj(pd.get("profile")).get("open")).get("items"))
    facts = sum(1 for x in items if x) if items else _count(_obj(_obj(pd.get("side")).get("profile")).get("questions"))
    if facts:
        said["questions"] = _n(facts, "fact") + " to fill in"
    waits = [said[k] for k in HEAD_ORDER if k in said]
    two = (f"Waiting on you: {', '.join(waits[:HEAD_MOST])}{', and more' if len(waits) > HEAD_MOST else ''}." if waits
           else str(header.get("none") or "") or NOTHING_WAITS)
    return f"{one} {two}".strip()


def mails(data):
    """live.mails: each mail the read could not place on one role, newest first, {id, from, subject, day, line,
    rows}: from the mail record (map_work.unplaced), and the model's line on it and its subject with no address
    (ui.home.place). from is who it is from as Home's mail steps say it, the name its From line gives, else the site
    of its address, never the address (page_model.sender_of), so a press on it is named with no address (the recheck
    of T27 session 4). rows are the
    roles it may belong to, in the read's order. Each also holds said, the mail's own sentence that decides it, through
    the plain steps as its subject is, for Home's toPlace only: build() leaves it out of live, which the store reads."""
    import map_work
    import page_model as pm
    ui = data.get("ui") or {}
    lines = {str(p.get("id")): p for p in (ui.get("home") or {}).get("place") or []}
    _, free = _speakers(_all_names(data), _today(data))  # their sender and their subject: the plain steps (ruling 3)
    out = []
    for m in map_work.unplaced():
        if m["id"] not in lines:
            continue  # a mail whose likely roles all moved on: the model offers no row for it
        sender = str(m.get("from") or "").strip()
        out.append({"id": m["id"], "from": pm.sender_of(sender) if sender else "", "subject": free(lines[m["id"]].get("subject", "")), "day": m.get("date", ""),
                    "line": free(lines[m["id"]].get("line")), "rows": [str(r[0]) for r in lines[m["id"]].get("rows") or []],
                    "said": free(m.get("said") or "")})
    return out


def _results(today=None):
    """The presses that came back up to today, newest first, from the whole ledger (map_work.ledger): {action,
    status, summary, day, finished, at}. A press still running past its time reads as cut off, as map_work.recent
    reads it, on the day it started. The model's work.recent holds the last map_work.RECENT entries only, so a
    count made on it would come up short on a busy day."""
    import map_work
    until = (today or dt.date.today()).isoformat()
    out = []
    for e in map_work.ledger():
        cut = map_work.is_cut(e)
        status = "cut" if cut else e.get("status", "")
        when = str(e.get("finished") or (e.get("started") if cut else "") or "")
        day = when[:10]
        if status not in RESULTS or not day or day > until:
            continue
        out.append({"action": e.get("action", ""), "status": status, "summary": map_work.CUT_OFF if cut else e.get("summary", ""),
                    "day": day, "finished": when, "at": str(e.get("at") or ""), "due": map_work.due_of(e),
                    "job": str((e.get("args") or {}).get("job") or "") if e.get("action") == "make-timer" else ""})
    return sorted(out, key=lambda e: (e["day"], e["finished"], e["at"]), reverse=True)


def came_back(data, today=None, results=None):
    """PD.home.cameBack: the presses that came back in the last 14 days, one line for each action, and one for each
    due line's work (the morning mail read, the Monday read) from the press timer, newest first:
    {day, action, n, what, agent, from, where, how, state}. A Make this timer press for a job that rides on the press
    timer now reads state gone, no longer needed, whatever came of it. They are read from the whole ledger (_results), not from
    the model's work.recent, which holds its last 20 entries only, so n counts every one of the 14 days. n is how
    many came back, and day, state and how are the newest one's, how being the runner's own line in the new words
    with every name of the tracker kept whole (ruling 2). No hour: the ledger's minute stays in the ledger."""
    today = today or _today(data)
    work = data.get("work") or {}
    back = int(work.get("back_days") or BACK_DAYS)
    since = (today - dt.timedelta(days=back)).isoformat()
    import map_work
    labels = {a.get("id"): a.get("label") or a.get("id") for a in work.get("actions") or []}
    place, _ = _agents()
    say, _ = _speakers(_all_names(data), today)
    rides = _riding(data)
    groups = {}
    for e in _results(today) if results is None else results:  # newest first
        if since <= e["day"] <= today.isoformat():
            # a Make this timer press for a job that rides on the press timer now is no longer needed, whatever came of it
            gone = bool(e.get("job")) and e["job"] in rides and e["status"] in ("failed", "refused", "cut")
            groups.setdefault((e["action"], e.get("due") or "", gone), []).append(e)
    out = []
    for (action, due, gone), got in groups.items():
        top = got[0]
        # a due line ran with the press timer for the work his yes asked for, so it goes by that name (T27 session 2)
        label = map_work.DUE_NAMES.get(due) or say(labels.get(action, action))
        p = place.get(action) or {}
        out.append({"day": top["day"], "action": action, "n": len(got),
                    "what": f"{label} ran once." if len(got) == 1 else f"{label} ran {len(got)} times.",
                    "agent": p.get("agent", ""), "from": "The press timer" if due else "A button",
                    "where": {"tab": p["tab"], "section": p["section"]} if p else {},
                    "how": GONE if gone else say(top["summary"]), "state": "gone" if gone else top["status"]})
    return sorted(out, key=lambda g: g["day"], reverse=True)


GONE = "No longer needed. The press timer runs it now."


def _riding(data):
    """The jobs that ride on the press timer: ride pickup on the runner's row of the job (interface 2 of T27 session 2),
    or in run_job.JOBS when the row does not say."""
    import map_work
    rows = {str(j.get("job")): j for j in ((data.get("controls") or {}).get("jobs") or []) if isinstance(j, dict)}
    return {job for job, spec in map_work.run_job.JOBS.items()
            if ((rows.get(job) or {}).get("ride") or spec.get("ride")) == map_work.RIDE and job != map_work.RIDE}


def _made(data):
    """The jobs whose own timer is made and that ride on nothing: the runner's row of the job says its timer
    (run_job.jobs_state), else its made day in run_job.JOBS. page_system._made holds the same rule for Settings."""
    import map_work
    run_job = map_work.run_job
    rows = {str(j.get("job")): j for j in ((data.get("controls") or {}).get("jobs") or []) if isinstance(j, dict)}
    return {job for job, spec in run_job.JOBS.items() if not run_job.rides(job)
            and (str(rows[job].get("timer") or "") not in ("", run_job.NO_TIMER) if job in rows else bool(spec.get("made")))}


def fresh(data, results=None):
    """PD.home.fresh: the last day each agent with a job ran, {agent: {day, late, timer}}, and late, the agents
    whose timer is late. The day is the job's last start (map_work.timers). The mail agent's is also the mail
    record's day (replies.last_read), and the agent that runs his presses also the day of the newest press that
    came back (_results), since a chat runs them as much as the timer does. timer is true for a job with a timer of
    its own and for each job that rides on the press timer once that timer is made, so the mail read and Apply what
    you saved read as the find does (T27 session 4). Apply what you saved keeps no log of its own: while it is on, its
    day is the press timer's last run that ran (map_work.press_runs), since each such run applies first."""
    import map_work
    import page_system
    import replies
    _, by_job = _agents()
    rows = {t["job"]: t for t in map_work.timers()}
    press_made = bool((rows.get(map_work.RIDE) or {}).get("timer"))
    out = {}
    for job, agent in by_job.items():
        t = rows.get(job) or {}
        out[agent] = {"day": str(t.get("last") or "")[:10], "late": bool(t.get("late")),
                      "timer": bool(t.get("timer")) or (t.get("ride") == map_work.RIDE and press_made)}
    each, t = by_job.get(page_system.EACH_PRESS_RUN), rows.get(page_system.EACH_PRESS_RUN) or {}
    if each and not out[each]["day"] and t.get("on") and t.get("ride") == map_work.RIDE:
        ran = map_work.press_runs()
        if ran:
            out[each]["day"] = max(ran).date().isoformat()
    try:
        r = replies.last_read()
    except ValueError:
        r = None
    mail = by_job.get("replies")
    if mail and r and str(r.get("day") or "") > out[mail]["day"]:
        out[mail]["day"] = str(r["day"])
    press = by_job.get("pickup")
    days = [e["day"] for e in (_results(_today(data)) if results is None else results)]
    if press and days and max(days) > out[press]["day"]:
        out[press]["day"] = max(days)
    out["late"] = [k for k, v in out.items() if v["late"]]
    return out


def last_sent(roles):
    """PD.home.lastSent: the latest day a role was sent and the companies sent that day."""
    days = [r["sent"] for r in roles.values() if r.get("sent")]
    if not days:
        return {"day": "", "names": []}
    day = max(days)
    return {"day": day, "names": sorted({r["co"] for r in roles.values() if r.get("sent") == day})}


def ready_to_send(data, held):
    """The built roles of Home that can go in: the model's list (ui.home.send) without a role the engine holds."""
    return [str(i) for i in ((data.get("ui") or {}).get("home") or {}).get("send") or [] if str(i) not in held]


def debrief_day(nxt, today):
    """The day of the round the model's Debrief names, YYYY-MM-DD, or '' when the next step of a room (roomNext) is
    no Debrief of a dated round. page_model.room writes that day only as he reads it (r, by page_model.dm: 2 Nov,
    with the year when it is not this year's), so it is read back here, and taken only when it reads back the same
    and is not after today, as every round a Debrief names is."""
    import page_model
    r = str(nxt.get("r") or "") if nxt.get("action") == "debrief" else ""
    for text in ((f"{r} {today.year}", r) if r else ()):
        try:
            d = dt.datetime.strptime(text, "%d %b %Y").date()
        except ValueError:
            continue
        if d <= today and page_model.dm(d, today) == r:
            return d.isoformat()
    return ""


def home(data, n, roles, mail, held, adv):
    """PD.home: steps, advice, toPlace, cameBack, fresh, lastSent, ruling, notDone and notProven, as the head of this
    file lists."""
    ui = data.get("ui") or {}
    h = ui.get("home") or {}
    apps = ui.get("apps") or {}
    details = _details(data)
    today = _today(data)
    steps = []
    if not roles:  # no role on the page yet: the first step is to add one, by its link or by a find
        steps.append({"kind": "start", "tag": "Start", "id": "start", "line": START_LINE, "button": "Paste a job link"})
    for i in [str(x) for x in h.get("rooms") or [] if str(x) in apps]:
        a, nxt = apps[i], (details.get(i) or {}).get("roomNext") or {}
        _, free = _speakers(_raw(a), today)
        step = {"kind": "interview", "tag": "Interview", "id": i, "co": tidy(a.get("company")), "role": tidy(a.get("role")),
                "line": free(a.get("homeSub")), "button": nxt.get("label") or "What happened",
                "action": nxt.get("action") or "outcome", "buttonAfter": "Read the prep"}
        gone = "" if a.get("next") else debrief_day(nxt, today)  # Home draws a room by its day, and Debrief once it is gone
        if a.get("next") or gone:
            step["when"] = {"day": a.get("next") or gone}
        steps.append(step)
    for c in h.get("held") or []:  # a mail held on a role they talk with him about: its record is where he says what happened
        i = str(c.get("id") or "")
        if i in apps:
            _, free = _speakers(_raw(apps[i]), today)  # the subject is the mail's own words, so the plain steps only
            step = {"kind": "heldmail", "tag": "Mail", "id": i, "co": tidy(apps[i].get("company")), "role": tidy(apps[i].get("role")),
                    "line": _stop(free(c.get("line"))), "button": "Open the role", "mail": str(c.get("kind") or "")}
            if c.get("subject"):  # the mail's subject with no address, under the clause in body type (finding day-2 of T27 session 4)
                step["subject"] = free(c["subject"])
            if c.get("pick"):  # a cancel on a room, or an invite on a role he ended: What happened opens with it picked, one Save logs it
                import page_words as pw
                step.update(button="What happened", pick=str(c["pick"]), pickLabel=pw.table("outcomes").get(c["pick"], ""))
            steps.append(step)
    for i in [str(x) for x in h.get("replied") or [] if str(x) in apps]:
        a = apps[i]
        _, free = _speakers(_raw(a), today)
        steps.append({"kind": "reply", "tag": "Reply", "id": i, "co": tidy(a.get("company")), "role": tidy(a.get("role")),
                      "line": free(a.get("homeSub")), "button": "Draft my answer"})
    say, _ = _speakers((), today)
    r = h.get("ruling") or None
    ruling = {"id": r["id"], "question": say(r.get("question")), "answers": list(r.get("choices") or [])} if r and r.get("id") else None
    if ruling:
        steps.append({"kind": "decision", "tag": "Decision", "id": ruling["id"], "line": ruling["question"], "button": "Answer",
                      "answers": ruling["answers"]})
    for m in mail:
        steps.append({"kind": "mail", "tag": "Mail", "id": m["id"], "line": m["line"], "button": "Which role is this?",
                      "action": "mail-row", "likely": m["rows"]})
    send = ready_to_send(data, held)
    if send:
        steps.append({"kind": "send", "tag": "Send", "n": len(send), "ids": send, "button": "Open To send",
                      "line": f"{_n(len(send), 'built role')} {'is' if len(send) == 1 else 'are'} ready to send.",
                      "goes": dict(zip(("tab", "section"), GOES["send"]))})
    if n.get("decide"):
        steps.append({"kind": "decide", "tag": "Decide", "n": n["decide"], "button": "Go through",
                      "line": f"{_n(n['decide'], 'found role')} {'waits' if n['decide'] == 1 else 'wait'} for your call.",
                      "filters": [{"key": k, "label": lab, "n": n[k]} for k, lab in FILTERS["decide"] if n.get(k)],
                      "goes": dict(zip(("tab", "section"), GOES["decide"]))})
    if n.get("build"):
        steps.append({"kind": "build", "tag": "Build", "n": n["build"], "ids": [str(i) for i in h.get("build") or []],
                      "button": "Pick roles",
                      "line": f"{_n(n['build'], 'judged role')} {'waits' if n['build'] == 1 else 'wait'} for a build.",
                      "filters": [{"key": k, "label": lab, "n": n[k]} for k, lab in FILTERS["build"] if n.get(k)],
                      "goes": dict(zip(("tab", "section"), GOES["build"]))})
    rides, made = _riding(data), _made(data)
    import page_system
    for s in h.get("setup") or []:
        press = s.get("press") or {}
        if press.get("action") == "make-timer" and str((press.get("args") or {}).get("job") or "") in rides:
            continue  # its job rides on the press timer now, so the timer is no longer needed (T27 session 2)
        if press.get("action") == "make-timer" and str((press.get("args") or {}).get("job") or "") in made:
            press = {}  # its timer is made already, so the runner refuses the press: the card is a tick to close
        step = {"kind": "setup", "tag": "Setup", "id": str(s.get("id")), "line": _stop(say(s.get("title"))),
                "button": "Set it up for me" if press.get("action") == "make-timer" else "I did it", "quiet": True,
                "goes": dict(zip(("tab", "section"), GOES["setup"]))}
        if press.get("action") == "make-timer":
            step["action"] = "make-timer"
            step["job"] = str((press.get("args") or {}).get("job") or "")
        elif press:  # the press the card names is its one button, with the box of the switch it needs, as on Settings, Setup
            step["press"] = page_system.step_press(say, page_system.agents_file(), press)
            step.update(button=step["press"]["label"], box=str(s.get("box") or ""))
        steps.append(step)
    show = list(((ui.get("advice") or {}).get("home")) or [])
    advice = {"made": adv["made"], "all": len(adv["cards"]), "show": show,
              "hidden": [{"id": c["id"], "because": "It shows on Profile."} for c in adv["cards"] if c["id"] not in show]}
    results = _results(today)  # the ledger read once for What came back and for the freshness of the presses
    return {"steps": steps, "advice": advice,
            "toPlace": [{k: m[k] for k in ("id", "from", "subject", "day", "line")} | {"likely": m["rows"], "said": m.get("said", "")}
                        for m in mail],
            "cameBack": came_back(data, today, results), "fresh": fresh(data, results), "lastSent": last_sent(roles),
            "ruling": ruling, "notDone": page_system.not_done(data), "notProven": page_system.not_proven(data)}


# ---------- advice, its sets, the checks, What happened and the reply ----------

BUTTON_KIND = {"build-rows": "build", "prepare": "prepare", "debrief": "debrief", "judge": "judge", "build-part": "build-part",
               "send-chrome": "send", "read-mail": "read-mail"}  # the press of a card, by the model's act.p


BUILDS_A_SET = "build-rows"  # the model's act.p of a card whose button builds the roles it names


def sets(data):
    """PD.sets: {card id: {name, ids, card}} for each advice card whose button builds a set of roles, keyed by the
    card's id and named by its title, as advice() shows the title. ids are the card's own, in its order."""
    ui = (data.get("ui") or {}).get("advice") or {}
    _, free = _speakers(_all_names(data), _today(data))
    return {c["id"]: {"name": free(c.get("title")), "ids": str((c.get("act") or {}).get("arg") or "").split(), "card": c["id"]}
            for c in ui.get("cards") or [] if (c.get("act") or {}).get("p") == BUILDS_A_SET}


def advice(data):
    """(PD.advice, live.advice) from the model's advice (ui.advice) and the day it was made (advice.read_latest).
    A card's words are Claude's free text, so they go through the plain steps only. What came of a card is the
    runner's line, so it is in the new words, as on What came back, with every name of the tracker kept whole. A
    card that builds a set points to it by its own id, which sets() keys."""
    import advice as adv
    ui = (data.get("ui") or {}).get("advice") or {}
    today = _today(data)
    say, free = _speakers(_all_names(data), today)
    try:
        made = str((adv.read_latest() or {}).get("made") or "")[:10]
    except SystemExit:
        made = ""
    home = set(ui.get("home") or [])
    cards = []
    for c in ui.get("cards") or []:
        act = c.get("act") or None
        button = None
        if act:
            button = {"label": act.get("label", ""), "kind": BUTTON_KIND.get(act.get("p"), act.get("p", ""))}
            if act.get("p") == BUILDS_A_SET:
                button["set"] = c["id"]
            elif act.get("id"):
                button["id"] = str(act["id"])
            for k in ("part", "words", "take"):
                if act.get(k):
                    button[k] = act[k]
        cards.append({"id": c["id"], "topic": c.get("topic", ""), "title": free(c.get("title")), "button": button,
                      "why": {"figures": free(c.get("evidence")), "source": free(c.get("source")), "rests": int(c.get("rests") or 0)},
                      "made": made, "onHome": c["id"] in home})
    done = [{"id": d["id"], "title": free(d.get("title")), "what": say(d.get("line")), "on": d.get("on", ""), "state": d.get("status", "")}
            for d in ui.get("done") or []]
    aside = [str(a["id"]) for a in ui.get("aside") or []]
    # each card he set aside with its title and its day as the model gives them, so Profile names it under What came of each card
    named = [{"id": str(a["id"]), "title": free(a.get("title")), "on": str(a.get("on") or "")} for a in ui.get("aside") or []]
    pd_advice = {"made": made, "cards": cards, "topics": sorted({c["topic"] for c in cards if c["topic"]}),
                 "chips": [say(c) for c in ui.get("chips") or []] if cards else [], "done": done, "hiddenForGood": aside,
                 "asideNamed": named}
    return pd_advice, {"open": [c["id"] for c in cards], "aside": aside}


def checks(data):
    """PD.checks, as the head of this file says."""
    import panel
    heads = tuple(f"{name}:" for name in panel.ARTIFACT.values())
    apps = (data.get("ui") or {}).get("apps") or {}
    today = _today(data)
    out = {}
    for i, det in _details(data).items():
        f = det.get("fields") or {}
        if not (str(f.get("panel_scores") or "").strip() or str(det.get("reviewer") or "").strip()):
            continue
        c = det.get("checks") or {}
        _, free = _speakers(_raw(apps.get(i) or {}), today)  # the panel's and the reviewer's own words: the plain steps
        panel_lines = _sentences(c.get("panel"))
        scores = [free(s) for s in panel_lines if s.startswith(heads)]
        line = " ".join(free(s) for s in [s for s in panel_lines if not s.startswith(heads)] + _sentences(c.get("reviewer")))
        out[i] = {"line": line, "scores": scores}
    return out


TAKES = (("sent", "SENT"), ("noresponse", "NO RESPONSE"), ("replied", "REPLIED"), ("interview", "INTERVIEW"), ("rejected", "REJECTED"))


def takes(data):
    """PD.takes, as the head of this file says."""
    import page_words as pw
    label = pw.table("outcomes")
    fits = (data.get("ui") or {}).get("whatFits") or {}
    return {stage: [label.get(w, w) for w in fits.get(status) or []] for stage, status in TAKES}


def reply(data):
    """PD.reply: the first reply that waits on him (ui.home.replied), {id, co, role, repliedOn, mails, note,
    contact, chips, wrote}, or {} when none waits. contact is the tracker's own contact_person cell, and nothing
    when the row holds none, so no name is read out of a sentence. note is the line on record about the reply. No
    next is written: no field holds a next step apart from that line."""
    ui = data.get("ui") or {}
    apps = ui.get("apps") or {}
    ids = [str(i) for i in (ui.get("home") or {}).get("replied") or [] if str(i) in apps]
    if not ids:
        return {}
    import page_model as pm
    i = ids[0]
    a, det = apps[i], _details(data).get(ids[0]) or {}
    f = det.get("fields") or {}
    today = _today(data)
    _, free = _speakers(_raw(a), today)
    said = free(pm.plain(f.get("next_action")))
    day = pm.iso(f.get("last_update"))
    return {"id": i, "co": tidy(a.get("company")), "role": tidy(a.get("role")), "repliedOn": day.isoformat() if day else "",
            "mails": [{"day": str(m.get("date") or ""), "kind": str(m.get("kind") or ""), "subject": free(m.get("subject")),
                       "from": str(m.get("from") or "")} for m in det.get("mails") or []],
            "note": [said] if said and not re.fullmatch(r"(?i)none\.?", said) else [],
            "contact": free(str(f.get("contact_person") or "").strip()), "chips": list(det.get("chatChips") or []), "wrote": ""}


# ---------- interviews ----------

PAST_PAIRS = ("Passed to", "Passed.")  # the two pairs of config/page_words.toml a past interview's outcome takes


def went(text):
    """A past interview's outcome after the plain steps, with the two pairs of [words] in config/page_words.toml
    written for it (ruling 26 of archive/tasks/T22/real/carry.md): Passed to and Passed., read from that file as it stands.
    No other pair, since the rest of the line is his or the company's words, so room and session stay. A text in
    double quotes is theirs and stays whole, and an old word counts only as a whole word."""
    import page_words as pw
    words = pw.table("words")
    pairs = {old: words[old] for old in PAST_PAIRS if old in words}
    if not text or not pairs:
        return text
    swap = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in sorted(pairs, key=len, reverse=True)) + r")(?!\w)")
    parts = pw.QUOTE.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = swap.sub(lambda m: pairs[m.group(0)], parts[i])
    return "".join(parts)


def interviews(data):
    """PD.interviews: open, each room by the model's order with its next step as the model gives it (roomNext and
    roomMore), the rooms gone quiet after them, past rooms (ui.interviews.past), and training, the link of his daily
    training page, or None when none is on record. A room's day is a day: no field holds an hour."""
    ui = data.get("ui") or {}
    apps = ui.get("apps") or {}
    iv = ui.get("interviews") or {}
    details = _details(data)
    today = _today(data)
    open_ = []
    for i in [str(x) for x in list(iv.get("rooms") or []) + list(iv.get("quiet") or []) if str(x) in apps]:
        a, det = apps[i], details.get(i) or {}
        _, free = _speakers(_raw(a), today)
        nxt = det.get("roomNext") or {}
        mine = [r for r in det.get("rounds") or [] if r.get("by") == "you"]
        tag = ("Coming up" if a.get("next") else "Quiet" if a.get("quiet") else
               "Debrief" if nxt.get("p") == "debrief" else "Waiting")
        room = {"id": i, "co": tidy(a.get("company")), "role": tidy(a.get("role")), "place": tidy(a.get("place")), "tag": tag,
                "line": free(a.get("homeSub")), "said": free(mine[-1]["said"]) if mine else "",
                "logged": str(mine[-1].get("at") or "")[:10] if mine else "",
                "rounds": [dict({"day": str(r.get("at") or "")[:10], "said": free(r.get("said")), "by": r.get("by", "")},
                                **({"cancelled": {"day": str(r["cancelled"].get("at") or "")[:10], "said": free(r["cancelled"].get("said"))}}
                                   if isinstance(r.get("cancelled"), dict) else {}))
                           for r in det.get("rounds") or []],
                "main": nxt.get("label") or "What happened", "action": nxt.get("action") or "outcome",
                "more": [m.get("label", "") for m in det.get("roomMore") or []],
                "moreActions": [m.get("action", "") for m in det.get("roomMore") or []],
                "coach": list(det.get("coachChips") or []), "words": "",
                "off": a.get("off") is True, "cancel": a.get("cancel") is True,
                # the round the answer marks, from the model, which holds a place only when it is one (0 is a place)
                "cancelRound": a["cancelRound"] if type(a.get("cancelRound")) is int else None,
                "cancelAt": a["cancelAt"] if type(a.get("cancelAt")) is int else None,
                "cancelKeeps": a.get("cancelKeeps") is True}
        if a.get("next"):
            room["when"] = {"day": a["next"]}
        open_.append(room)
    _, free = _speakers((), today)
    past = [{"date": p.get("date", ""), "who": free(p.get("who")), "outcome": went(free(p.get("outcome")))} for p in iv.get("past") or []]
    route = str((data.get("prepare") or {}).get("route") or "")
    training = {"url": route, "label": "Open your daily training"} if route.startswith("https://") else None
    import page_words as pw
    return {"open": open_, "past": past, "training": training, "cancelled": dict(pw.table("cancelled"))}


# ---------- what the store needs ----------

HOLD_WHY = {"via": "It waits for your answer on roles found this way, so a build and a send leave it alone.",
            "link": "It has no link to apply, so a build and a send leave it alone."}


def hold(data):
    """live.hold: {id: line} for each role the engine holds off Build and off the send list (map_work.held, the
    one reading run_action.py shares), with the line that says why."""
    import map_work
    via = map_work.hold_via()
    out = {}
    for i, det in _details(data).items():
        f = dict(det.get("fields") or {})
        if det.get("sheet") == "Radar":
            f.setdefault("radar_id", i)
        if map_work.held(f, via=via):
            found = str(f.get("found_via") or "").lower()
            out[i] = HOLD_WHY["via" if any(v in found for v in via) else "link"]
    return out


# ---------- the size line of the inline data (plan section 1.6) ----------

INLINE_LINE = 600_000  # bytes of the JSON at the page's marker. tests/test_real_page.py fails over it. No builder moves it.
WARN_AT = 540_000  # 90 percent of it
WARN = "The page data is at 90 percent of its line. More of it can load when asked, as the older roles do."
CODE_LINE = 580_000  # bytes of the page's code, its sources without a whole-line comment. tests/test_real_page.py fails over it
CODE_WARN_AT = 522_000  # 90 percent of it
CODE_WARN = "The page code is at 90 percent of its line. Trim it before the page takes more."


def inline_size(pd, live):
    """The bytes of the JSON put at the page's marker, written as control_page.page_new writes it."""
    text = (json.dumps({"pd": pd, "live": live}, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    return len(text.encode("utf-8"))


def whole_size(data, pd, live):
    """The bytes of the whole inline data: this half (pd, live) and the system half, which control_page.build_new
    merges after this one. The line is for the whole, so page_system.build runs here once more to measure it."""
    import page_system
    other = page_system.build(data) or {}
    return inline_size(dict(pd, **(other.get("pd") or {})), dict(live, **(other.get("live") or {})))


def warn(size):
    """Print the one line of the plan once the inline data passes 90 percent of its line, and give it, else ''."""
    if size > WARN_AT:
        print(WARN, file=sys.stderr)
        return WARN
    return ""


def code_size():
    """The bytes of the page's code: each source of control_page.SOURCES without a whole-line comment, as the page
    carries it and tests/test_real_page.py measures it."""
    import control_page as cp
    return sum(len(cp.COMMENT_LINE.sub("", cp._page_source(name)).encode("utf-8")) for name in cp.SOURCES)


def warn_code(size):
    """Print the code's line once the page code passes 90 percent of CODE_LINE, and give it, else ''."""
    if size > CODE_WARN_AT:
        print(CODE_WARN, file=sys.stderr)
        return CODE_WARN
    return ""


def build(data):
    """The roles side of pd and live, from the model: the keys the head of this file lists. old is the rest of each
    row of Set aside and Ended, which control_page.build_new merges as it merges pd and live."""
    import control_page as cp
    as_of = stamp(data)
    roles = rows(data)
    n, side = counts(data, roles)
    ui = data.get("ui") or {}
    held = hold(data)
    mail = mails(data)
    adv, live_advice = advice(data)
    page, old = older(roles)  # cut last: the counts, the regions and Home read every row whole
    pd = {"as_of": as_of, "roles": page, "regions": regions(roles), "n": n, "side": side,
          "order": order(data), "header": header(data), "sets": sets(data),
          "home": home(data, n, roles, mail, held, adv), "interviews": interviews(data), "reply": reply(data), "advice": adv,
          "checks": checks(data), "takes": takes(data)}
    live = {"built": data["as_of"], "title": data.get("title", ""), "files": dict(cp.SIBLINGS),
            "advice": live_advice, "hold": held, "mails": [{k: v for k, v in m.items() if k != "said"} for m in mail],
            "whatFits": {k: list(v) for k, v in (ui.get("whatFits") or {}).items()},
            "dateText": str(ui.get("dateText") or "")}
    # The size line is for the whole inline data, so control_page.build_new calls warn() once after it merges the halves.
    return {"pd": pd, "live": live, "old": old}
