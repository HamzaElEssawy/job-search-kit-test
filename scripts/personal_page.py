#!/usr/bin/env python3
"""The Profile tab of the control page: his whole situation, read from the repo, where he changes what he sees.

Usage
  python3 scripts/personal_page.py record <id> <at> <note>          log one change as applied
  python3 scripts/personal_page.py record <id> <at> <note> --gone   log one whose item left the page

The note shows beside the item on his Profile tab, so it is one plain sentence in his terms: no file name,
commit, switch key or card code.

The Profile tab is about him, not the system: where he stands, form answers, open facts, salary, facts
and stories, interviews, social presence and our top work. scripts/control_page.py imports this file.

Open facts are the facts a form or a build waited on because his profile does not hold them, read from
profile/open_facts.toml, one [[fact]] each with id, title, missing, asked, home and added, and for a
date fact date = true and used, the date a form entered meanwhile. Each is an item with a box for his
words, applied like any other change: on canon only after his yes in a session. Then the answer bank
points to it, and the fact leaves the file.
A date fact says "This date is past" once the date it gives has passed: an open fact by the date a form
used meanwhile, and an answer or a stand whose title names a start or availability by the first written
date in it that has passed (1 February 2027, February 2027). A month passes when it ends. A day with no
year, a year alone and a date in digits are not read, since their day is not sure.
build() is the whole Profile tab, which the page loads from profile.json beside it, items_index()
names each item's title and home, and waiting() reads the changes he saved, for the Apply steps in
the docstring of scripts/control_page.py.

A line that opens on TBD, the mark a starter kit writes for a fact not on record yet (controls.unset), reads
Not filled in yet with what it asks for in plain words, and its item carries open, so the page's box says Fill this
in. Such a line is not one of the open facts: those are the facts a form waited on, and the count is theirs. The
role the canon template gives as an example, its title and company still in angle brackets, is no role. At the end
of the build each line he reads goes through the plain steps of the page (page_words.plain), as the page shows it.

A source that is not there gives an empty section, which the page shows as Nothing here yet, so a
new person's page builds before their profile is full. The sources only his repo holds, the retro
files, his salary card and his LinkedIn card, give nothing when they are absent.

Every item on the tab has an id and a home. He changes an item and it is saved as
changes/profile.<item id> with choice, words, at and status "waiting". Choice is words, true,
false, fixed or keep. control_page.py splits it into <folder>/changes/<item id>.json, the body read
here. The page never deletes one, and a newer save on the same item replaces it. A session applies
each in its home (a change on canon waits for his yes in the session, any other change on the page
is his word, the tracker only through tracker.py, nothing re-sent to a company), then records it with
record and the at the Apply steps print. A change whose item is no longer on the page is told to him in one line and
recorded with --gone, so it stops waiting.

A change waits until profile/page_changes.toml holds its at, so a newer save on an applied item
waits again. Nothing is written back to the page's database.

Two boxes write their home with no chat, a timer run too, since neither needs judgement (write_own, which the Apply
steps run), and each is recorded at once. A new story of Facts and stories goes in profile/stories.md as a story of its
own under Added on the page, in the file's own form, and a CV or a letter tells it once canon holds it. A writing sample
goes in profile/own_words.md as he typed it, with the next number and the count in its head, under Typed on the page, a
section at the end of the file, so the numbers keep the file's order and none moves (a review cites an excerpt by its
number). A kit's file numbers nothing, so there it goes at the end of Typed, in that file's own form. The page reads
back what he typed whatever marks it holds: only a comment on lines of its own is a template's example, and his words
are never one, since each story or sample starts its own line with its own mark (COMMENT).
One save holds one story or one sample, and a newer save on the box before a run
replaces it, so the box offers Change while one waits. A CV header of Where you stand, one per preset of config/me.toml
[cv.presets], has a box too, but canon's Contact and geo presets hold the same table, so a change on one waits for his
yes in a chat, which writes both in one commit. His name and contacts live in canon and in config/me.toml [owner], so
their home names both, and a change on them waits for his yes in a chat in the same way, with the files apply.md Step 4
names.
"""
import datetime as dt
import functools
import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls  # noqa: E402
import map_controls  # noqa: E402
import page_words  # noqa: E402
from control_page import PAGE_URL  # noqa: E402,F401  the Profile tab's page
SKILL = ROOT / ".claude" / "skills" / "job-application-assistant"
CANON = SKILL / "01-candidate-profile.md"
SUBMIT = SKILL / "08-submit.md"
STORIES = ROOT / "profile" / "stories.md"
CLAIMS = ROOT / "profile" / "claims.toml"
PRESENCE = ROOT / "profile" / "presence.toml"
APPLIED = ROOT / "profile" / "page_changes.toml"
EVIDENCE = ROOT / "retro" / "claims_evidence_2026-10-29.json"
ROOMS = ROOT / "retro" / "11_TIMELINE_room.md"
INTERVIEWS = ROOT / "documents" / "interviews"
APPLICATIONS = ROOT / "documents" / "applications"
EYES = ROOT / "config" / "eyes.toml"
OPEN_FACTS = ROOT / "profile" / "open_facts.toml"
ME = ROOT / "config" / "me.toml"  # the CV headers, [cv.presets]
WORDS = ROOT / "profile" / "own_words.md"  # the writing samples
CHANGES = "changes"
CHOICES = {"words", "true", "false", "fixed", "keep"}
ITEM_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,120}$")
POSITIVE = {"REPLIED", "INTERVIEW", "OFFER", "HIRED", "OFFER DECLINED"}


class PageError(SystemExit):
    pass


def read(p):
    try:
        return p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise PageError(f"{controls.rel(p)} not found. The Profile tab reads it, restore it from git.")


def load_toml(p):
    try:
        with open(p, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise PageError(f"{controls.rel(p)} not found. The Profile tab reads it, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        raise PageError(f"{controls.rel(p)} does not parse: {e}")


def slug(s, limit=60):
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return s[:limit].strip("-") or "item"


def section(md, heading, level=2):
    """The text under a markdown heading, up to the next heading of the same or a higher level."""
    lines = md.splitlines()
    mark = "#" * level + " "
    out, inside = [], False
    for line in lines:
        if line.startswith("#"):
            hashes = len(line) - len(line.lstrip("#"))
            if inside and hashes <= level:
                break
            if line.startswith(mark) and line[len(mark):].strip().startswith(heading):
                inside = True
                continue
        if inside:
            out.append(line)
    if not inside:
        raise PageError(f"no '{mark}{heading}' heading found")
    return "\n".join(out).strip("\n")


def bullets(text):
    """Top-level '- ' bullets, each with its indented sub-bullets joined in as lines."""
    out = []
    for line in text.splitlines():
        if line.startswith("- "):
            out.append([line[2:].strip()])
        elif line.startswith("  ") and line.strip().startswith("- ") and out:
            out[-1].append(line.strip()[2:].strip())
        elif line.strip() and out and line.startswith("  "):
            out[-1][-1] += " " + line.strip()
    return out


LABEL = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$", re.S)


def label_of(b):
    """('Label', 'rest') for a bullet that opens with a bold label, else (None, bullet)."""
    m = LABEL.match(b)
    if not m:
        return None, b
    k, rest = m.group(1).rstrip(":.").strip(), m.group(2).lstrip(":., ").strip()
    if ":" in k:
        k, extra = k.split(":", 1)
        rest = (extra.strip() + " " + rest).strip()
    return k.strip(), rest


E23 = re.compile(r"\bpresent\b|payment|subscription", re.I)


_E23 = {}


def e23_on():
    """Whether his card e23 is in config/eyes.toml, the card that keeps two LinkedIn notices off his page."""
    try:
        key = (str(EYES), EYES.stat().st_mtime)
    except OSError:
        return False
    if key not in _E23:
        _E23.clear()
        _E23[key] = any(c.get("id") == "e23" for c in eyes_cards())
    return _E23[key]


def off_page(text):
    """text without the sentences card e23 keeps off his page: LinkedIn's payment notice and a line
    canon keeps off the page. With no card e23 the text stays whole."""
    if not e23_on():
        return " ".join(sentences(text))
    keep = [x for x in sentences(text) if not ("linkedin" in x.lower() and E23.search(x))
            and not re.search(r"\be23\b|\bPresent\b", x)]
    return " ".join(keep)


def optional(fn):
    """The text a reader finds, or nothing when its file or heading is not there."""
    try:
        return fn()
    except PageError:
        return ""


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"(])", text.strip())
    return [p.strip() for p in parts if p.strip()]


NOT_FILLED = "Not filled in yet"


def _sentence(text):
    """text as a sentence of its own: a capital first and a stop at its end."""
    t = str(text).strip()
    if not t:
        return ""
    t = t[0].upper() + t[1:]
    return t if t.endswith((".", "!", "?")) else t + "."


def unfilled(text):
    """(True, the line as he reads it) for a line his profile does not hold yet: empty, or opening on TBD, the mark a
    starter kit writes (controls.unset, the one rule of a value not set). It reads Not filled in yet, and what the line
    asks for follows in plain words: TBD - ask (city, country) reads Not filled in yet. City, country. Any other line
    comes back as (False, the line)."""
    s = "" if text is None else str(text)
    if not controls.unset(s):
        return False, s
    rest = controls.TBD.sub("", s, count=1).strip() if s.strip() else ""
    hint = re.match(r"\(([^()]*)\)\.?\s*(.*)$", rest, re.S)
    if hint:  # a hint in brackets reads as a sentence of its own
        out = " ".join(x for x in (NOT_FILLED + ".", _sentence(hint.group(1)), _sentence(hint.group(2))) if x)
    elif rest.startswith(","):
        out = _sentence(NOT_FILLED + rest)
    elif rest[:1] in (".", ":"):
        out = " ".join(x for x in (NOT_FILLED + ".", _sentence(rest[1:])) if x)
    else:
        out = " ".join(x for x in (NOT_FILLED + ".", _sentence(rest)) if x)
    return True, out


def unfilled_lines(lines):
    """(open, lines) for an item of several lines: each line that is not on record reads Not filled in yet, and the item
    is open while one does. An item with no line at all is not on record either."""
    got = [unfilled(x) for x in lines] or [unfilled("")]
    return any(o for o, _ in got), [t for _, t in got]


# ---------- sections ----------

# Where you live and Limits on where you work are the keys a newer kit's facts file ships, in plain words. His facts and
# an older kit's keep Physical base and Constraints, so both are read (newcomer-7 of the check before the merge of T27
# session 5).
STAND_KEYS = ["Physical base", "Where you live", "Status", "Availability", "Constraints", "Limits on where you work", "Languages",
              "Name", "Email", "Website", "LinkedIn", "Phones", "Nationality"]
# The lines config/me.toml [owner] holds too, for every CV, letter and form: a change waits for his yes in a chat, which
# writes both homes and the files apply.md Step 4 names in one commit.
CONTACT_KEYS = {"Name", "Email", "Website", "LinkedIn", "Phones"}


def stands(canon, roles):
    ident = optional(lambda: section(canon, "Identity"))
    got = {}
    for b in bullets(ident):
        k, v = label_of(b[0])
        if k:
            got[k] = v
    items = []
    for k in STAND_KEYS:
        if k in got:
            open_, text = unfilled(got[k])
            items.append({"id": "stand-" + slug(k), "title": k, "text": text if open_ else plain(got[k]), "open": open_,
                          "home": "01-candidate-profile.md, Identity" + (", and config/me.toml [owner]" if k in CONTACT_KEYS else "")})
    # The first degree of canon's Education table, the one in progress or the latest, titled by its name
    # before the first comma. A row still "TBD - ask" is not a degree yet.
    edu = optional(lambda: section(canon, "Education"))
    degree = next((r for r in table_rows(edu)[1:] if len(r) >= 4 and r[0] and not r[0].upper().startswith("TBD")), None)
    if degree:
        title = degree[0].split(",")[0].strip()
        items.append({"id": "stand-" + slug(title), "title": title, "text": f"{degree[0]}. {degree[1]}. {degree[2]}. {degree[3]}",
                      "open": False, "home": "01-candidate-profile.md, Education"})
    return {"items": items, "counts": counts(roles), "headers": headers()}


def presets_of(me):
    """{name: [place, phone]} of [cv.presets] in a parsed config/me.toml, each a list of two texts."""
    got = (me.get("cv") or {}).get("presets") or {}
    return {k: [str(v[0]), str(v[1])] for k, v in got.items() if isinstance(v, list) and len(v) == 2}


def preset_word(name):
    """A preset's name as his page says it: Europe for EU, and a name of its own as it is."""
    from page_model import PRESET_WORDS
    return PRESET_WORDS.get(name.upper()) or (name.title() if len(name) > 3 else name)


def header_ids(presets):
    """{item id: preset name}, cv-<name>, unique even for two names one slug gives."""
    seen = set()
    return {unique("cv-" + slug(n), seen): n for n in presets}


def headers():
    """One item per CV header in config/me.toml [cv.presets]: the place and the phone a CV shows at its top, by where
    the role is. Canon's Contact and geo presets hold the same table, so the home names both, and his words in its box
    wait for his yes in a chat, which changes both. No file gives none."""
    items = []
    presets = presets_of(load_toml(ME) if ME.exists() else {})
    for item_id, name in header_ids(presets).items():
        place, phone = presets[name]
        gap = [controls.unset(place), controls.unset(phone)]
        open_ = any(gap)
        text = (f"{NOT_FILLED}. The place and the phone at the top of your CV." if all(gap) else
                " ".join(f"{w} not filled in yet." if g else _sentence(v) for w, g, v in (("Place", gap[0], place), ("Phone", gap[1], phone))))
        items.append({"id": item_id, "title": f"CV header, {preset_word(name)}", "text": text, "open": open_,
                      "home": f"01-candidate-profile.md, Contact and geo presets, and config/me.toml [cv.presets] {name}"})
    return items


def counts(roles):
    by = {}
    sent = 0
    for r in roles:
        s = str(r.get("status") or "").strip().upper()
        by[s] = by.get(s, 0) + 1
        if r.get("sent_date"):
            sent += 1
    positive = sum(n for s, n in by.items() if s in POSITIVE)
    built = sum(str(r.get("status") or "").strip().upper() == "BUILT" and r.get("_sheet") != "Archive" for r in roles)  # as Home counts them
    return {"sent": sent, "positive": positive, "rejected": by.get("REJECTED", 0),
            "interview": by.get("INTERVIEW", 0), "replied": by.get("REPLIED", 0),
            "built": built, "no_response": by.get("NO RESPONSE", 0)}


PROVENANCE = r"confirmed|\bcard e\d|\bhis (?:answer|words|yes|own|word)\b|\d{4}-\d{2}-\d{2}"


@functools.lru_cache(maxsize=1)
def provenance():
    """The pattern of a bracket that only says where a fact came from, with the owner's first name from
    config/me.toml, so the code holds no name of its own and a kit owner's name works the same."""
    try:
        with open(ROOT / "config" / "me.toml", "rb") as f:
            name = str((tomllib.load(f).get("owner") or {}).get("first_name") or "").strip()
    except (OSError, tomllib.TOMLDecodeError):
        name = ""
    return re.compile(PROVENANCE + (rf"|\b{re.escape(name)}\b" if name else ""), re.I)


def plain(text):
    """A canon line as he reads it on the tab: brackets that only say where a fact came from (confirmed by him
    2026-09-19, his answer on card e47) leave, since they are notes for Claude, not his facts (his note of 5 Nov on
    the design). Brackets that hold a fact, such as (native) or (remote), stay. The file keeps every word."""
    out, depth, start, keep = [], 0, 0, []
    s = str(text)
    for i, ch in enumerate(s):
        if ch == "(":
            if depth == 0:
                keep.append(s[start:i])
                start = i
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
            if depth == 0:
                inner = s[start:i + 1]
                keep.append("" if provenance().search(inner) else inner)
                start = i + 1
    keep.append(s[start:])
    line = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s{2,}", " ", "".join(keep))).strip()
    return no_codes(line) or no_codes(s)


def no_codes(text):
    """A line he reads on the tab, without the card codes its brackets of where it came from name: (his yes, 29 Oct,
    card e02) reads (his yes, 29 Oct), and (card e18) leaves."""
    s = re.sub(r"\s*\(card e\d+\)", "", str(text))
    return re.sub(r",\s*card e\d+\b", "", s)


def answers(submit):
    bank = optional(lambda: section(submit, "Answer bank by question type"))
    items = []
    for b in bullets(bank):
        k, v = label_of(b[0])
        if not k:
            continue
        open_, lines = unfilled_lines([no_codes(x) for x in sentences(v)])
        items.append({"id": "ans-" + slug(k), "title": k, "lines": lines, "open": open_,
                      "home": f"08-submit.md answer bank, {k}"})
    return {"items": items}


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
# A written date: 1 February 2027, February 2027 or Feb 2027. Capitals only, so the verb may is no month.
WRITTEN_DATE = re.compile(r"\b(?:(\d{1,2})\s+)?(" + "|".join(m[:3] + f"(?:{m[3:]})?" if len(m) > 3 else m for m in MONTHS)
                          + r")\.?,?\s+(\d{4})\b")
DATE_TITLE = re.compile(r"\b(?:start|availab)", re.I)  # an answer or a stand whose answer is the date he can start


def dates_in(text):
    """[(the words, the last day they name)] for each written date in text, in order. A month's last day is its end."""
    out = []
    for m in WRITTEN_DATE.finditer(str(text or "")):
        mon = next(i for i, x in enumerate(MONTHS, 1) if x.startswith(m.group(2)))
        year = int(m.group(3))
        try:
            last = (dt.date(year, mon, int(m.group(1))) if m.group(1)
                    else dt.date(year + mon // 12, mon % 12 + 1, 1) - dt.timedelta(days=1))
        except ValueError:
            continue
        out.append((m.group(0).rstrip(".,"), last))
    return out


def past_line(text, today=None):
    """One plain line when a date the text names has passed, the first such date, else ''."""
    today = today or dt.date.today()
    gone = next((words for words, last in dates_in(text) if last < today), "")
    return f"**This date is past: {gone}.** Say the new one in your words." if gone else ""


def mark_past(items, today=None):
    """Each answer or stand whose title names a start or availability says so when its date has passed: past holds the
    line, and the line leads what he reads of it."""
    for it in items:
        if not DATE_TITLE.search(str(it.get("title") or "")):
            continue
        body = it.get("lines") if "lines" in it else it.get("text", "")
        line = past_line(" ".join(body) if isinstance(body, list) else body, today)
        if line:
            it["past"] = line
            if "lines" in it:
                it["lines"] = [line] + list(it["lines"])
            else:
                it["text"] = f"{line} {it.get('text', '')}".strip()
    return items


def open_facts(today=None):
    """The facts a form or a build waited on because the profile does not hold them, each an item with a box for his
    words: what is missing, who asked, and for a date fact the date a form used meanwhile, marked once it has passed."""
    data = load_toml(OPEN_FACTS).get("fact", []) if OPEN_FACTS.exists() else []
    items, seen = [], set()
    for f in data:
        for k in ("id", "title", "missing", "asked", "home"):
            if not isinstance(f.get(k), str) or not f[k].strip():
                raise PageError(f"profile/open_facts.toml fact {f.get('id', '?')}: {k} is missing")
        if not ITEM_ID.match(f["id"]) or f["id"] in seen:
            raise PageError(f"profile/open_facts.toml fact {f['id']!r}: the id must be new and use letters, digits and dashes")
        seen.add(f["id"])
        lines = [f"**What is missing.** {f['missing']}", f"**Who asked.** {f['asked']}"]
        used = str(f.get("used") or "").strip() if f.get("date") else ""
        past = past_line(used, today) if used else ""
        if used:
            lines.append(f"**Used meanwhile.** {used}.")
        items.append({"id": "open-" + f["id"], "title": f["title"], "lines": ([past] if past else []) + lines,
                      "date": bool(f.get("date")), "past": past, "home": f["home"]})
    cap = ("Facts a form or a build waited on, since your profile does not hold them. Your words on one reach your "
           "profile after your yes in a session, as you ruled on 30 Oct. Then the next form that asks fills it.")
    return {"items": items, "cap": cap if items else ""}


FIGURE = re.compile(r"^(.+?)\s+(EUR|GBP|USD|MYR|CHF|SEK|DKK|PLN)\s+([\d.]+K?)\.?$")


def unique(base, seen):
    """base, or base-2, base-3 and on when an earlier item took it, so the first keeps its id and a change saved on it
    still finds it."""
    out, n = base, 1
    while out in seen:
        n += 1
        out = f"{base}-{n}"
    seen.add(out)
    return out


def salary(canon, submit, eyes):
    comp = optional(lambda: section(canon, "Compensation"))
    items, seen = [], {"sal-form-rule"}  # a second plain bullet or a company named twice never repeats an id
    for b in bullets(comp):
        k, v = label_of(b[0])
        title = k or "Rule"
        open_, text = unfilled(v)
        items.append({"id": unique("sal-" + slug(title), seen), "title": title, "text": text, "open": open_,
                      "home": "01-candidate-profile.md, Compensation"})
    bank = optional(lambda: section(submit, "Answer bank by question type"))
    for b in bullets(bank):
        k, v = label_of(b[0])
        if k == "Salary":
            open_, lines = unfilled_lines([no_codes(x) for x in sentences(v)])
            items.append({"id": "sal-form-rule", "title": "How forms get it", "lines": lines, "open": open_,
                          "home": "08-submit.md answer bank, Salary"})
    card = next((c for c in eyes if c["id"] == "e20"), None)
    figures = []
    if card:
        for part in card["what"].split(","):
            m = FIGURE.match(part.strip())
            if not m:
                continue
            company = m.group(1).strip()
            figures.append({"id": unique("sal-fig-" + slug(company), seen), "title": company, "text": f"{m.group(2)} {m.group(3)}",
                            "home": "08-submit.md answer bank, Salary"})
    where = f'your ruling card "{card["title"]}" on Home' if card else "your rulings"
    return {"items": items, "figures": figures, "figures_from": where}


ROLE_HEAD = re.compile(r"^### (.+)$")
EXAMPLE_ROLE = re.compile(r"<[A-Z][^<>]*>")  # the template's example role: <Title> - <Company> (<Mon YYYY> to ...)


def role_facts(bullets_of):
    """(open, facts) for the bullets of a role: each fact not on record reads Not filled in yet, and the role is open
    while one does."""
    facts = []
    for b in bullets_of:
        text = b[0]
        core = text.startswith("(core)")
        open_, text = unfilled(re.sub(r"^\((core|optional)[^)]*\)\s*", "", text))
        facts.append({"text": text, "core": core, "more": b[1:], "open": open_})
    return any(f.pop("open") for f in list(facts)) if facts else False, facts


def roles_of(canon):
    exp = optional(lambda: section(canon, "Professional Experience"))
    out, cur = [], None
    for line in exp.splitlines():
        m = ROLE_HEAD.match(line)
        if m:
            cur = {"head": m.group(1).strip(), "lines": []}
            out.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    items, seen = [], set()
    for r in out:
        if EXAMPLE_ROLE.search(r["head"]):
            continue
        body = "\n".join(r["lines"]).strip()
        lead = [ln for ln in body.splitlines() if ln.strip() and not ln.startswith("- ") and not ln.startswith("  ")]
        open_, facts = role_facts(bullets(body))
        # two roles at one company (a promotion) share a slug, so the second is role-<company>-2
        items.append({"id": unique("role-" + slug(r["head"].split(" - ")[-1].split("(")[0]), seen), "title": r["head"],
                      "lead": " ".join(lead), "facts": facts, "open": open_, "home": f"01-candidate-profile.md, {r['head']}"})
    comm = optional(lambda: section(canon, "Community and Independent Projects"))
    open_, facts = role_facts(bullets(comm))
    for f in facts:
        f["core"] = False
    if facts:
        items.append({"id": "role-community", "title": "Community and independent projects", "lead": "", "facts": facts,
                      "open": open_, "home": "01-candidate-profile.md, Community and Independent Projects"})
    return items


STORY = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$", re.S)
# A template's example: a comment that opens a line and closes one, as a kit's file writes it. A story or a sample he
# saved opens its line with its own mark (**, > or its number), so a comment mark inside his words stays his words.
COMMENT = re.compile(r"^[ \t]*<!--.*?-->[ \t]*$", re.M | re.S)


def stories_of(md):
    out, group, seen = [], "", set()
    for block in re.split(r"\n\s*\n", COMMENT.sub("", md)):
        block = block.strip()
        if block.startswith("## "):
            group = block[3:].splitlines()[0].strip()
            rest = "\n".join(block.splitlines()[1:]).strip()
            if not rest:
                continue
            block = rest
        m = STORY.match(block)
        if not m or not group or group.startswith("Claims checked"):
            continue
        title = m.group(1).rstrip(".")
        rest = m.group(2)
        quote, source = rest, ""
        if "\nSource:" in rest:
            quote, source = rest.split("\nSource:", 1)
        pats = re.findall(r'\("([^"]+)"\)', source)
        out.append({"id": unique("story-" + slug(group + " " + title, 70), seen), "group": group, "title": title,
                    "quote": quote.strip(), "source": "Source: " + source.strip() if source.strip() else "",
                    "patterns": pats, "home": "profile/stories.md"})
    return out


def claims_of(evidence):
    data = load_toml(CLAIMS).get("claim", []) if CLAIMS.exists() else []
    by = {c["id"]: c for c in evidence}
    items = []
    for c in data:
        for k in ("id", "title", "claim", "said_in", "canon"):
            if not isinstance(c.get(k), str) or not c[k].strip():
                raise PageError(f"profile/claims.toml claim {c.get('id', '?')}: {k} is missing")
        ev = by.get(c["evidence"]) if c.get("evidence") else {}
        if ev is None and evidence:
            raise PageError(f"profile/claims.toml claim {c['id']}: evidence {c['evidence']} is not in {EVIDENCE.name}")
        ev = ev or {}
        check = ev.get("check") if isinstance(ev.get("check"), dict) else {}
        words = [{"quote": off_page(w.get("quote", "")), "where": f"{w.get('file', '')}:{w.get('line', '')}"}
                 for w in ev.get("his_words", [])[:3] if off_page(w.get("quote", ""))]
        items.append({"id": "claim-" + c["id"], "title": c["title"], "claim": c["claim"], "said_in": c["said_in"],
                      "canon": c["canon"], "verdict": check.get("final_verdict") or ev.get("verdict", ""),
                      "note": off_page(c.get("note") or ev.get("note", "")), "words": words, "card": c.get("card", ""),
                      "home": "01-candidate-profile.md and profile/stories.md"})
    return items


def facts(canon):
    evidence = json.loads(read(EVIDENCE)) if EVIDENCE.exists() else []
    return {"roles": roles_of(canon), "stories": stories_of(read(STORIES)) if STORIES.exists() else [], "claims": claims_of(evidence),
            "claims_from": "the evidence check of 29 Oct on his own words" if evidence else "", "adds": adds()}


ADDED = "Added on the page"  # the group of profile/stories.md that holds the stories he adds on the Profile tab
NUMBERED = re.compile(r"^(\d+)\. \*\*(?:Typed|Spoken), ", re.M)  # an excerpt of profile/own_words.md
# The section at the end of profile/own_words.md that holds the samples he types on the Profile tab, numbered on from
# the last excerpt, so no number he has moves and the numbers keep the file's order
TYPED_HERE = "Typed on the page"
STORY_SAY = ("A story you tell, in your own words. It joins your stories as you wrote it. A CV or a letter tells it once your "
             "facts hold it too.")
SAMPLE_SAY = ("A few lines you wrote yourself, as you typed them. Claude reads them for how you sound and never copies them. "
              "Leave out other people's names, salary figures and health or family details.")


def samples(text):
    """How many writing samples a file holds: its numbered excerpts, or in a kit's form each quote line outside a comment."""
    return len(NUMBERED.findall(text)) or len(re.findall(r"^> \S", COMMENT.sub("", text), re.M))


def adds():
    """The two boxes of Facts and stories that add to a file, a new story and a writing sample. His words in them are
    written there with no chat (story_write, sample_write)."""
    text = read(WORDS) if WORDS.exists() else ""
    n = samples(text)
    return [{"id": "add-story", "title": "A new story", "text": STORY_SAY, "open": False, "home": f"profile/stories.md, {ADDED}"},
            {"id": "add-sample", "title": "Writing samples", "text": f"{n} on record. {SAMPLE_SAY}" if n else f"None on record yet. {SAMPLE_SAY}",
             "open": False, "home": f"profile/own_words.md, {TYPED_HERE if NUMBERED.search(text) else 'Typed'}"}]


def table_rows(text):
    out = []
    for line in text.splitlines():
        if line.startswith("|") and not re.match(r"^\|\s*-", line):
            out.append([c.strip() for c in line.strip().strip("|").split("|")])
    return out


PREP_NAME = re.compile(r"prep|pack|brief", re.I)  # a room's prep pack, by its file name, as page_model.prep_text reads it


def is_prep(name):
    return bool(PREP_NAME.search(name)) and not name.startswith(("prepass_", "job_posting"))


def squash(s):
    """A name with only its letters and digits, so O'Neil's, oneils and Acme.io, acmeio read alike."""
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def own_folder(r, outreach=""):
    """The row's own application folder, where /interview saves its prep pack: its build_slug, else the folder its
    outreach file names, else the folder of the saved posting its link names. None when it has none."""
    import map_work
    slug_ = str(r.get("build_slug") or "").strip()
    for name in ([slug_] if slug_ else []) + re.findall(r"documents/applications/([A-Za-z0-9_.-]+)/", outreach or ""):
        if ".." not in name and (APPLICATIONS / name).is_dir():
            return APPLICATIONS / name
    f = map_work.postings().get(map_work._url_key(r.get("posting_url"))) if r.get("posting_url") else None
    return f.parent if f else None


def outreach_of(r):
    """The text of the row's outreach file, which may name its application folder, or ''."""
    o = str(r.get("outreach_file") or "").strip()
    o = ROOT / o if o and not o.startswith(("/", "~")) else None
    return o.read_text(encoding="utf-8", errors="replace") if o and o.is_file() else ""


def rooms(roles):
    md = read(ROOMS) if ROOMS.exists() else ""
    rows = table_rows(optional(lambda: section(md, "One row per room")))
    body = rows[1:]
    scores = table_rows(optional(lambda: section(md, "Scores, one rubric")))
    s_head, s_body = (scores[0], scores[1:]) if scores else ([], [])
    files = sorted(p.name for p in INTERVIEWS.glob("*.md")) if INTERVIEWS.is_dir() else []
    items, used = [], set()
    for r in body:
        if len(r) < 7:
            continue
        date = r[0].replace("⚠️", "").strip()
        day = date[:10]
        transcript = next((f for f in files if f.startswith(day)), "")
        if transcript:
            used.add(transcript)
        rubric = []
        mmdd = day[5:]
        for i, h in enumerate(s_head):
            if i and h.endswith(mmdd) and re.match(r"\d{4}-\d{2}-\d{2}", day):
                for sr in s_body:
                    if i < len(sr):
                        m = re.match(r"^(\d)\b", sr[i])
                        if m:
                            rubric.append({"item": sr[0], "score": int(m.group(1)), "why": sr[i][2:].strip()[:220]})
        items.append({"id": "room-" + slug(day + " " + r[1], 70), "date": date, "who": r[1], "round": r[2],
                      "outcome": r[3], "broke": r[4], "landed": r[5], "signal": r[6], "rubric": rubric,
                      "transcript": f"documents/interviews/{transcript}" if transcript else "",
                      "home": "retro/11_TIMELINE_room.md, or /interview debrief"})
    for f in files:
        if f in used:
            continue
        first = read(INTERVIEWS / f).splitlines()[0].lstrip("# ").strip()
        items.append({"id": "room-" + slug(f[:-3], 70), "date": f[:10], "who": first, "round": "", "outcome": "",
                      "broke": "", "landed": "", "signal": "", "rubric": [],
                      "transcript": f"documents/interviews/{f}", "home": "retro/11_TIMELINE_room.md, or /interview debrief"})
    items.sort(key=lambda x: x["date"], reverse=True)
    booked = []
    taken = None  # {folder: row id} of the folders rows own, read once when a room has no folder of its own
    for r in roles:
        if str(r.get("status") or "").upper() != "INTERVIEW":
            continue
        company = str(r.get("company") or "")
        own = own_folder(r, outreach_of(r))
        folders = [own] if own else []
        base = re.sub(r"^the\s+", "", company.split("(")[0].strip(), flags=re.I)  # The Acme Group reads Acme Group
        name, first = squash(base), squash(base.split(" ")[0])
        if not folders and name and APPLICATIONS.is_dir():
            if taken is None:
                # each row's folder, found as a room's own is, its outreach file included (a row may be named only there)
                taken = {f: str(x.get("id")) for x in roles for f in [own_folder(x, outreach_of(x))] if f}
            # a room with no folder of its own takes the folders named for its company that no other row owns
            folders = [d for d in sorted(APPLICATIONS.iterdir()) if d.is_dir() and taken.get(d, str(r.get("id"))) == str(r.get("id"))
                       and (squash(d.name).startswith(name) or squash(d.name.split("_")[0]) == first)]
        prep = []
        for d in folders:
            prep += [controls.rel(p) for p in sorted(d.iterdir()) if p.is_file() and is_prep(p.name)][:8]
        if INTERVIEWS.is_dir() and first:
            prep += [controls.rel(p) for p in sorted(INTERVIEWS.glob("*.md"))
                     if is_prep(p.name) and first in [squash(w) for w in p.stem.split("_")[1:]]]
        booked.append({"id": f"booked-{r.get('id')}", "company": company, "role": str(r.get("role") or ""),
                       "row": r.get("id"), "sent": day_of(r.get("sent_date")), "last": one(r.get("last_update")),
                       "prep": prep, "home": f"tracker row {r.get('id')}, through tracker.py"})
    return {"items": items, "booked": booked, "from": "your room notes and transcripts" if items else ""}


def presence():
    d = load_toml(PRESENCE) if PRESENCE.exists() else {}
    angles = d.get("angle", [])
    found = d.get("finding", [])
    items = []
    for f in found:
        fid = f.get("id", "")
        if not ITEM_ID.match(str(fid)):
            raise PageError(f"profile/presence.toml finding {fid!r}: the id needs letters, digits and dashes")
        home = "your LinkedIn, you change it" if f.get("where") == "LinkedIn" else "your website, fixed in its own session"
        items.append(dict(f, id="pres-" + fid, home=home))
    return {"angles": angles, "items": items, "read_on": d.get("read_on", ""), "panel": d.get("panel", ""),
            "linkedin_source": d.get("linkedin_source", ""), "site_source": d.get("site_source", "")}


def file_text(path):
    if not path:
        return ""
    p = Path(path) if Path(path).is_absolute() else ROOT / path
    if p.suffix == ".pdf" and p.with_suffix(".tex").exists():
        p = p.with_suffix(".tex")
    if not p.exists():
        return ""
    if p.suffix == ".pdf":
        try:
            if shutil.which("pdftotext"):
                return subprocess.run(["pdftotext", str(p), "-"], capture_output=True, text=True, encoding="utf-8",
                                      errors="replace", timeout=20).stdout
            import pymupdf as fitz  # PyMuPDF, which a kit installs where pdftotext is missing
            with fitz.open(str(p)) as doc:
                return "\n".join(page.get_text() for page in doc)
        except (OSError, subprocess.SubprocessError, ImportError, RuntimeError, ValueError):
            return ""
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def pattern_hits(text, story):
    for pat in story["patterns"]:
        rx = re.escape(pat).replace(r"\.\.\.", ".{0,80}").replace(r"\ \.\.\.\ ", ".{0,80}")
        rx = rx.replace(r"\|", "|")
        try:
            if re.search(rx, text, re.I | re.S):
                return True
        except re.error:
            continue
    return False


def room_companies(rooms_seen):
    """The first word of each room's company in retro/11_TIMELINE_room.md, lower case."""
    out = set()
    for w in rooms_seen:
        name = re.split(r"[(,]", w)[0].strip()
        first = slug(name).split("-")[0]
        if first:
            out.add(first)
    return out


def had_room(r, companies):
    """A row whose company had a room and whose own status or notes say this application got it."""
    s = str(r.get("status") or "").upper()
    first = slug(str(r.get("company") or "")).split("-")[0]
    if first not in companies:
        return False
    return s in {"REJECTED", "PARKED"} or "reported an interview" in str(r.get("notes") or "").lower()


def best(roles, stories, rooms_seen):
    companies = room_companies(rooms_seen)
    items = []
    for r in roles:
        s = str(r.get("status") or "").upper()
        room = had_room(r, companies)
        if s not in POSITIVE and not room:
            continue
        files = []
        for col, kind in (("cv_file", "CV"), ("cover_letter_file", "letter"), ("outreach_file", "messages")):  # in his words
            v = str(r.get(col) or "").strip()
            if v and v.upper() != "NONE":
                p = Path(v) if Path(v).is_absolute() else ROOT / v
                if p.exists() or p.with_suffix(".tex").exists():  # the card lists the files that are there, never a gone one
                    files.append({"kind": kind, "path": v.replace(str(Path.home()), "~"), "here": True})
        text = file_text(str(r.get("cv_file") or "").strip())
        receipts = [st["title"] for st in stories if text and pattern_hits(text, st)]
        items.append({"id": f"best-{r.get('id')}", "row": str(r.get("id")), "company": str(r.get("company") or ""),
                      "role": str(r.get("role") or ""), "status": s, "sent": day_of(r.get("sent_date")), "files": files,
                      "receipts": receipts, "why": "replied or booked a room" if s in POSITIVE else "got a room",
                      "panel": panel_total(r.get("panel_scores")), "reviewer": reviewer_passes(r.get("notes")),
                      "home": "profile/stories.md, and the build files"})
    items.sort(key=lambda x: (OUTCOME.get(x["status"], 9) if x["why"] != "got a room" else 5, -x["panel"], -x["reviewer"],
                              x["sent"] or "9999"))
    return {"items": items}


OUTCOME = {"HIRED": 0, "OFFER": 1, "OFFER DECLINED": 2, "INTERVIEW": 3, "REPLIED": 4}  # a room that ended ranks 5


def panel_total(v):
    """The judge panel's score of the build, as one number: the sum of each part's build score out of its total,
    so a row the panel never scored ranks last. 0 for none."""
    found = re.findall(r"build (\d+)/(\d+)", str(v or ""))
    return round(sum(int(a) / int(b) for a, b in found if int(b)), 3)


def reviewer_passes(v):
    """How many times the row's notes say the reviewer passed or cleared it."""
    return len(re.findall(r"reviewer[^.|]*?\b(pass|passed|passes|clean|cleared)\b", str(v or ""), re.I))


def day_of(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v.strftime("%Y-%m-%d")
    return str(v or "")[:10]


def one(v, limit=200):
    s = " ".join(str(v or "").split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


# ---------- the whole page ----------

def tracker_roles():
    import tracker
    wb = tracker.load()
    out = []
    for sheet in ("Pipeline", "Archive"):
        if sheet in wb.sheetnames:
            out += [dict(d, _sheet=sheet) for d in tracker.rows(wb[sheet])]
    return out


def eyes_cards():
    return load_toml(EYES).get("ruling", []) if EYES.exists() else []


def applied():
    d = load_toml(APPLIED) if APPLIED.exists() else {}
    out = {}
    for c in d.get("change", []):
        out.setdefault(c["id"], []).append(c)
    return out


def build(roles=None):
    roles = tracker_roles() if roles is None else roles
    canon, submit = (read(p) if p.exists() else "" for p in (CANON, SUBMIT))
    eyes = eyes_cards()
    f = facts(canon)
    today = dt.date.today()
    page = {
        "read_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "url": PAGE_URL,
        "stands": stands(canon, roles),
        "answers": answers(submit),
        "open": open_facts(today),
        "salary": salary(canon, submit, eyes),
        "facts": f,
        "rooms": rooms(roles),
        "presence": presence(),
        "best": None,
        "applied": {k: dict(v[-1], ats=[c.get("at") for c in v]) for k, v in applied().items()},
    }
    page["best"] = best(roles, f["stories"], [r["who"] for r in page["rooms"]["items"]])
    mark_past(page["stands"]["items"] + page["answers"]["items"], today)
    for st in page["facts"]["stories"]:
        st.pop("patterns", None)
    return as_read(page, today)


def as_read(page, today=None):
    """The lines he reads on the tab through the plain steps of the page (page_words.plain), as its P.reword.plain shows
    them: a file in code marks reads as its plain name, a date as the page writes one, and a bare code leaves. The
    sections the page draws through those steps only, so a text he pastes, such as a change to his LinkedIn, stays as
    written."""
    say = lambda t: page_words.plain(t, today=today) if isinstance(t, str) else t
    for it in page["stands"]["items"] + page["stands"]["headers"] + page["facts"]["adds"] + page["salary"]["items"] + page["salary"]["figures"]:
        if "text" in it:
            it["text"] = say(it["text"])
        if "lines" in it:
            it["lines"] = [say(x) for x in it["lines"]]
    for it in page["answers"]["items"] + page["open"]["items"]:
        it["lines"] = [say(x) for x in it["lines"]]
    for r in page["facts"]["roles"]:
        r["lead"] = say(r["lead"])
        for f in r["facts"]:
            f["text"], f["more"] = say(f["text"]), [say(x) for x in f["more"]]
    return page


def items_index(page):
    """{item id: (title, home)} for every item the page offers a change on. Ids are unique."""
    out = {}

    def add(it, title=None):
        if it["id"] in out:
            raise PageError(f"two items on the page share the id {it['id']}")
        out[it["id"]] = (title or it.get("title") or it.get("who") or it.get("company"), it["home"])

    for k in ("stands", "answers", "open"):
        for it in (page.get(k) or {}).get("items", []):
            add(it)
    for it in (page.get("stands") or {}).get("headers", []) + (page.get("facts") or {}).get("adds", []):
        add(it)
    for it in page["salary"]["items"]:
        add(it)
    for it in page["salary"]["figures"]:
        add(it, f"Salary figure for {it['title']}")  # Home names it so, where a company alone does not say it is a figure
    for it in page["facts"]["roles"] + page["facts"]["stories"] + page["facts"]["claims"]:
        add(it)
    for it in page["rooms"]["items"]:
        add(it, f"{it['date']} {it['who']}")
    for it in page["rooms"]["booked"]:
        add(it, f"{it['company']} (booked)")
    for it in page["presence"]["items"]:
        add(it)
    for it in page["best"]["items"]:
        add(it, f"{it['company']}, {it['role']}")
    return out


# ---------- changes ----------

def read_saved(folder):
    """[(item id, body)] of the changes in folder/changes (or in folder), as control_page.py split them."""
    base = Path(folder)
    d = base / CHANGES if (base / CHANGES).is_dir() else base
    if not d.exists():
        return []
    if not d.is_dir():
        raise PageError(f"{folder} is not a folder of saved changes")
    files = list(d.glob("*.json"))
    if any(time.time() - f.stat().st_mtime > map_controls.STALE_S for f in files):
        raise PageError(f"{d} holds files from an earlier read. Read the changes into a new empty folder.")
    return map_controls._docs(d)


def waiting(folder, index=None, done=None):
    """[(item or None, body)] for each saved change whose at is not in profile/page_changes.toml, oldest first."""
    index = items_index(build()) if index is None else index
    done = applied() if done is None else done
    out = []
    for doc_id, body in read_saved(folder):
        if body.get("status") != "waiting":
            continue
        at = map_controls.at_of(body)
        if any(c.get("at") == at for c in done.get(doc_id, [])):
            continue
        out.append((index.get(doc_id), dict(body, id=doc_id, at=at)))
    return sorted(out, key=lambda x: x[1]["at"])


def said(body):
    choice = body.get("choice")
    words = str(body.get("words") or "").strip()
    head = {"true": "marked it true", "false": "marked it false", "fixed": "marked it fixed",
            "keep": "keep it as it is"}.get(choice, "")
    if head and words:
        return f"{head}: {words}"
    return head or words or "(nothing written)"


def toml_str(s):
    return json.dumps(str(s), ensure_ascii=False)


def record_change(item_id, at, note):
    """Log one change as applied in profile/page_changes.toml. False when that at is there already."""
    if any(c.get("at") == at for c in applied().get(item_id, [])):
        return False
    if not APPLIED.exists():
        APPLIED.write_text(HEADER, encoding="utf-8")
    entry = (f"\n[[change]]\nid = {toml_str(item_id)}\nat = {toml_str(at)}\n"
             f"applied_on = {toml_str(dt.date.today().isoformat())}\nnote = {toml_str(note)}\n")
    with open(APPLIED, "a", encoding="utf-8") as f:
        f.write(entry)
    load_toml(APPLIED)
    return True


# ---------- the boxes that write their home with no chat ----------

def _left(line, home=""):
    return {"done": False, "line": line, "files": [], "home": home}


def _after(text, heading, entry):
    """text with entry at the end of the section under heading, before the next heading of its level, or at the end."""
    m = re.search(rf"(?m)^{re.escape(heading)}[ \t]*$", text)
    nxt = re.search(r"(?m)^## ", text[m.end():]) if m else None
    pos = m.end() + nxt.start() if nxt else len(text)
    rest = text[pos:]
    return text[:pos].rstrip("\n") + "\n\n" + entry + ("\n" + rest if rest else "")


def story_write(words, day):
    """His story in profile/stories.md as a story of its own, in the file's own form, under Added on the page: the first
    line is its title when more lines follow, else its first sentence. A title the file holds gets a number."""
    lines = [x for x in (" ".join(x.replace("**", "").split()) for x in words.splitlines()) if x]
    if len(lines) > 1 and len(lines[0]) <= 80:
        title, body = lines[0], " ".join(lines[1:])
    else:
        body = " ".join(lines)
        title = re.split(r"(?<=[.!?])\s", body, maxsplit=1)[0]
        title = title if len(title) <= 60 else title[:60].rsplit(" ", 1)[0]
    title = title.strip().rstrip(".:!?,").strip() or "A story"
    text = read(STORIES) if STORIES.exists() else "# Stories and receipts\n"
    taken = {s["title"] for s in stories_of(text)}
    name, n = title, 1
    while name in taken:
        n += 1
        name = f"{title} ({n})"
    quote = body if body.startswith('"') and body.endswith('"') else f'"{body}"'
    entry = (f"**{name}.** {quote}\nSource: written on the Profile tab of the control page, {day.day} {day:%b %Y}. Not in your "
             "facts yet, so a CV or a letter tells it only once 01-candidate-profile.md holds it, after a yes in a chat.\n")
    head = f"## {ADDED}"
    if re.search(rf"(?m)^{re.escape(head)}[ \t]*$", text):
        text = _after(text, head, entry)
    else:
        claims = re.search(r"(?m)^## Claims checked", text)
        block = f"{head}\n\n{entry}\n"
        text = text[:claims.start()] + block + text[claims.start():] if claims else text.rstrip("\n") + "\n\n" + block.rstrip("\n") + "\n"
    STORIES.write_text(text, encoding="utf-8")
    return {"done": True, "line": f"added to profile/stories.md, {ADDED}, as {name}", "files": [STORIES], "home": "",
            "note": f"Added to your stories as {name}."}


def sample_write(words, day):
    """His sample in profile/own_words.md, as he typed it, each new line marked with a slash. A file of numbered excerpts
    gets the next number and its count, at the end of Typed on the page, the section at the end of the file it starts
    when it has none, so every number he has stays on its excerpt and the numbers keep the file's order. A kit's file
    takes its own form at the end of Typed, a quote with its day."""
    quote = " / ".join(x.strip() for x in words.splitlines() if x.strip())
    text = read(WORDS) if WORDS.exists() else "# Your own words\n\n## Typed\n\n## Spoken\n"
    nums = [int(x) for x in NUMBERED.findall(text)]
    section = TYPED_HERE if nums else "Typed"
    if nums:
        entry = (f"{max(nums) + 1}. **Typed, {day.day} {day:%b %Y}.** Source: `profile/page_changes.toml`, typed on the Profile "
                 f"tab of the control page.\n   > {quote}\n")
    else:
        entry = f'> "{quote}" (typed on the Profile tab, {day.isoformat()})\n'
    if not re.search(rf"(?m)^## {re.escape(section)}[ \t]*$", text):
        text = text.rstrip("\n") + f"\n\n## {section}\n"
    text = _after(text, f"## {section}", entry)
    if nums:
        text = re.sub(r"\b\d+ short excerpts\b", f"{len(nums) + 1} short excerpts", text, count=1)
    WORDS.write_text(text, encoding="utf-8")
    return {"done": True, "line": f"added to {controls.rel(WORDS)}, {section}", "files": [WORDS], "home": "",
            "note": "Added to your writing samples."}


def write_own(item_id, body):
    """A new story or a writing sample he saved, written in its home now and recorded as applied, since neither needs
    judgement. A timer run writes them too. None for any other item, a CV header among them, and for a choice that is not
    his words. Else {done, line, files, home}: done False leaves it for a session, line says why, and home, when it is set,
    is the home it waits on there."""
    words, at = str(body.get("words") or "").strip(), str(body.get("at") or "")
    if body.get("choice") != "words" or not words:
        return None
    if not re.match(r"^\d{4}-\d{2}-\d{2}T", at):
        return _left("its save holds no time it was saved at")
    day = dt.date.fromisoformat(at[:10])
    if item_id == "add-story":
        got = story_write(words, day)
    elif item_id == "add-sample":
        got = sample_write(words, day)
    else:
        return None
    if got and got["done"]:
        record_change(item_id, at, got.pop("note"))
        got["files"] = [controls.rel(x) for x in got["files"] + [APPLIED]]
    return got


def cmd_record(args, folder=None):
    gone = args[3:] == ["--gone"]
    if len(args) != 3 + gone:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    item_id, at, note = args[:3]
    index = items_index(build())
    if (item_id in index) == gone:
        print(f"record: the id {item_id!r} is {'still' if gone else 'not'} on the page"
              + ("" if gone else ". Record a change whose item left the page with --gone."), file=sys.stderr)
        return 1
    if not re.match(r"^\d{4}-\d{2}-\d{2}T", at):
        print(f"record: {at!r} is not the at the change was saved with", file=sys.stderr)
        return 1
    if not record_change(item_id, at, note):
        print(f"{item_id} at {at} is already recorded.")
        return 0
    print(f"{item_id} recorded as applied. Commit {controls.rel(APPLIED)} with its home file, then build and publish "
          "the control page.")
    return 0


HEADER = """# Changes he made on the Profile tab of the control page that a session applied.
# scripts/personal_page.py record writes each entry. The page shows an item applied while its saved
# change carries the same at. Never edited by hand.
"""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["record"]:
        return cmd_record(argv[1:])
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
