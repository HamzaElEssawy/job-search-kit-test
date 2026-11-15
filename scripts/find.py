#!/usr/bin/env python3
"""Find roles: run the channels in [find] that need no sign-in, and keep Radar triaged.

Usage
  python3 scripts/find.py channels                 every channel, on or off, and whether it needs his sign-in
  python3 scripts/find.py run [channel] [--dry]    run the channels that are on and need no sign-in
  python3 scripts/find.py slugs                    add the boards found in tracker URLs to config/boards/
  python3 scripts/find.py radar                    open Radar rows, fresh ones listed, stale ones counted
  python3 scripts/find.py add <url>                one role he dropped on the control page, added to Radar

add takes one https link, checked by full match against URL below, the pattern of the add actions in
config/actions.toml. A link is data and never a command. It reads the posting through ats.fetch_posting for
the title, company and place. A link already on any sheet, or a company and role already tracked, adds
nothing and prints "Already tracked: <where>". Otherwise it adds a Radar row with found_via "page", fit by
high_fit_patterns and the gambling and crypto flags his values set (one they skip lands too, flagged), and prints "Added R<id>: <company> | <role>". Either way
one plain line comes last, such as "Saved Acme for later, under To decide.", since the page shows the last
line a press printed.
When the posting does not load, the row still lands with the link and what the link itself names, the
ATS board or the site for the company and the last words of the path for the role, and a line says so.

run reads [find] in config/controls.toml: the titles, exclusions and places to keep, the
US remote places, the freshness window, the cap per run, the gambling patterns and
the High fit patterns. Each role is checked against the tracker (posting_url and apply_url on
every sheet, and company plus role) and against job_scraper/seen_jobs.json, so nothing lands
twice. Two postings of one company and role in the same run land once, the first in the order of the cap below, and
the other counts as already tracked, so the cap counts only what lands (found by the check before the merge of T27
session 5, 15 Nov).
New roles go to Radar through tracker.py radar-add, with found_via "boards (<ats>)".
--dry prints and writes nothing. A role seen once is not offered again.

Radar triage: a role reaches Radar only when it passes the title, exclusion, place and
freshness filters, so the clear no's never land. A place kept only by the word remote is
US only when every place it names matches find.remote_outside, so USA - Remote is US only
while Remote Europe, Remote (US, EU), Paris / New York (remote), Amsterdam or San Francisco, Remote
worldwide and a bare Remote are not. A bare Remote beside a US city names no place of its own, so
San Francisco / Remote and Remote / New York are US only. A cell splits at a slash, semicolon, bar, ampersand,
plus, en dash, em dash, middle dot, bullet, spaced dash and the words or and and. An unspaced hyphen
splits two places too, as in USA-Germany, but not beside remote, a state code or a word such as based,
so US-Remote, US-CA-Menlo Park and US-based are one place. Every piece of a comma list counts. A US
state code removes only itself, so Boston, MA is Boston and Dubai, New York, NY lands. With the country
after it, it also vouches for the place before it, so Menlo Park, CA, USA is US only. Words set off by a
space alone are one part, so Remote US Germany is US only, since nothing tells it from Remote US freight
brokerage. A city this list does not know is not, so Remote, Ohio, USA lands.
An address that opens on the US is the US, as the job sites of large employers write an office (i05, 14 Nov): the
country with a state code after it, as in US, CA, Santa Clara, United States of America, or the country, a spaced dash
and a city with its state code, as in USA - Chicago, IL, West Adams St. A code beside a code is a list of countries, so
US, CA, UK is not one. Nationwide names no place, so Remote - USA - Nationwide is US only. His places are read without a
street's name and without a place of his named inside a part read as in the US (ats.place_words), so 17 Avenue de
l'Europe is not Europe, and US-CA-Dublin, Dublin, CA, USA and USA - Dublin, CA are not his Dublin. A place
find.remote_outside names too stays his, and Dublin, CA alone stays Dublin, since CA can be Canada.
A US only role drops only when its posting says it must be in the US. The text is what its board sent in
the same answer, with no other request, and find.remote_outside_text holds the sentences that require the US,
such as must be based in the US or authorized to work in the United States. A role whose text says no such
thing lands, and its why_it_fits says so. A board that sends no text, SmartRecruiters today, drops it on its
places alone. He ruled on this on the card e40 on the Home tab of the control page, his word of 4 Nov: drop it
only when the requirement clearly says the US. An empty find.remote_outside brings these roles back, and an
empty find.remote_outside_text brings back every one whose board sent its text. This decides only what the
board sweep adds, also when /scrape runs it. It never touches a Radar row, and WebSearch, his Chrome lists, a row he pastes and /apply never read it. A
dropped role is not marked seen, and the place filter off turns this off too. Each new row gets fit High or Medium from
high_fit_patterns, and a US only role that lands comes in as Medium whatever its title, since High is for a role in
his places (i12, 14 Nov). Over the cap, High fit and the newest postings go first, and the rest wait
for the next run. A gambling or crypto role, by find.gambling_patterns and find.crypto_patterns, gets
the flag its values switch sets (values.gambling, values.crypto): ask before building, built with the
flag stated, none on build. One its switch skips never lands, and the run counts it. They start as
ask for gambling and flag for crypto. A row older than radar_stale_days with no decision is stale: kept
as a record and never offered.

The boards channel reads config/boards/<ats>.txt, one slug per line, "slug | Company" when
the company name is written differently from the slug. Lines starting with # are comments.
A Workday slug is tenant.wdN/site. While find.workday_live is false, every run reads those
boards and holds their rows apart from the cap. Held rows print and never reach Radar or the
seen store. A real run counts them in logs/find/workday_held.json. Find preview runs --dry.
Set FIND_BOARDS, FIND_SEEN and FIND_WD_HELD to use another boards folder, seen store or held log (tests do this).
"""
import concurrent.futures as cf
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path

import ats
import tracker
from controls import get as control

ROOT = Path(__file__).resolve().parent.parent
BOARDS = Path(os.environ.get("FIND_BOARDS") or ROOT / "config" / "boards")
SEEN = Path(os.environ.get("FIND_SEEN") or ROOT / "job_scraper" / "seen_jobs.json")
WD_HELD = Path(os.environ.get("FIND_WD_HELD") or ROOT / "logs" / "find" / "workday_held.json")

# The link a press may add: the pattern of add-role, add-judge and add-build in config/actions.toml.
URL = re.compile(r"""https://[A-Za-z0-9.-]{3,253}(/[^\s"'<>\\]{0,500})?""")

# ats.detect names -> the board readers in ats.FUNCS
BOARD_READERS = {"greenhouse": "gh", "lever": "lever", "ashby": "ashby", "workable": "workable",
                 "recruitee": "recruitee", "smartrecruiters": "smartr", "personio": "personio",
                 "teamtailor": "teamtailor", "workday": "workday"}
# A channel that needs his sign-in never runs here. A press on his page runs it, in a chat with Chrome open, and press
# holds the label of that press in config/actions.toml. Look in my LinkedIn saved list reads the saved list, and Look
# on every channel reads the boards he signs in to, runs the web search and reads the saved list too.
CHANNELS = {
    "boards": {"signin": False, "what": "public ATS boards listed in config/boards/"},
    "linkedin_saved": {"signin": True, "what": "his LinkedIn saved list",
                       "press": "Look in my LinkedIn saved list or Look on every channel"},
    "lennys": {"signin": True, "what": "any job board he signs in to", "press": "Look on every channel"},
}


def rx(key, empty=""):
    """The switch's patterns as one. An empty list is empty, which matches every text, or the empty given: "(?!)"
    for a list of what to drop, so an empty one drops nothing, as a new person's kit starts."""
    return re.compile("|".join(control(key, list)) or empty, re.I)


def settings():
    return {
        "keep": rx("find.title_patterns"), "drop": rx("find.title_exclude", "(?!)"), "geo": rx("find.locations"),
        "outside": ats.outside_rx(), "need": ats.need_patterns(),
        "geo_on": control("find.board_location_filter", bool),
        "days": control("find.posted_within_days", int), "cap": control("find.cap_per_run", int),
        "gambling": rx("find.gambling_patterns"), "crypto": rx("find.crypto_patterns"),
        "high": rx("find.high_fit_patterns"),
        "stale": control("find.radar_stale_days", int),
        "values": {"gambling": control("values.gambling", str), "crypto": control("values.crypto", str)},
    }


# The flag a role gets by what its sector's values switch says. A sector on build gets none.
VALUE_FLAGS = {"ask": "ask before building", "flag": "built with the flag stated", "skip": "your values skip it"}


def value_flags(who, cfg):
    """(flags, skip) for one role by its company and title: each sector whose find patterns name it, with what its
    values switch says, and the first sector a switch skips, or ''."""
    flags, skip = [], ""
    for sector, rule in cfg["values"].items():
        if rule == "build" or not cfg[sector].search(who):
            continue
        flags.append(f"{sector}: {VALUE_FLAGS.get(rule, rule)}")
        skip = skip or (sector if rule == "skip" else "")
    return ", ".join(flags), skip


def day(s):
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(s or ""))
    try:
        return dt.date.fromisoformat(m.group(0)) if m else None
    except ValueError:
        return None


# What a role listed only in US places carries to Radar when its posting does not say it must be in the US.
BACK = "It lists only US places, and its posting does not say you must be in the US."


def judge(title, company, location, posted, cfg, today, text=None):
    """(keep, reason or None, fit, flags) for one board role. text is the posting text its board sent, or None.
    A kept role listed only in US places has BACK as its reason, so its row says why it is there, and comes in as Medium."""
    title = title or ""
    if not cfg["keep"].search(title):
        return False, "title", None, ""
    if cfg["drop"].search(title):
        return False, "excluded title", None, ""
    if cfg["geo_on"] and not cfg["geo"].search(ats.place_words(location, cfg["geo"], cfg["outside"])):
        return False, "place", None, ""
    us = ats.remote_us(location, text, cfg["geo"], cfg["outside"], cfg["need"])[0] if cfg["geo_on"] else ""
    if us == "place":
        return False, "remote US only", None, ""
    if us == "posting":
        return False, "posting requires the US", None, ""
    d = day(posted)
    if cfg["days"] and d and (today - d).days > cfg["days"]:
        return False, "older than find.posted_within_days", None, ""
    flags, skip = value_flags(f"{company} {title}", cfg)
    if skip:
        return False, f"skipped by your values on {skip}", None, ""
    fit = "High" if cfg["high"].search(title) and us != "back" else "Medium"  # High is for a role in his places (i12)
    return True, BACK if us == "back" else None, fit, flags


def read_boards():
    """[(ats name, slug, company)] from config/boards/<ats>.txt."""
    out = []
    for name in sorted(BOARD_READERS):
        f = BOARDS / f"{name}.txt"
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            slug, _, company = (x.strip() for x in line.partition("|"))
            out.append((name, slug, company or slug))
    return out


def tracked():
    """Normalised URLs and company|role keys already in the tracker, on every sheet."""
    wb = tracker.load()
    urls = set()
    for sheet in ("Pipeline", "Radar", "Archive"):
        for d in tracker.rows(wb[sheet]):
            for c in ("posting_url", "apply_url"):
                if d.get(c):
                    urls.add(tracker.normalise_url(d[c]))
    return urls, tracker.all_keys(wb)


def load_seen():
    try:
        return json.loads(SEEN.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"seen": {}}


def read_board(entry):
    name, slug, company = entry
    try:
        jobs = ats.FUNCS[BOARD_READERS[name]](slug)
    except Exception:
        jobs = None
    return entry, jobs  # None when the board did not answer


def hold(rows, today):
    """Merge the Workday rows a real run held into WD_HELD: today once in its days, and each posting once
    by its normalised URL, its first_seen kept. A log it cannot read is kept as .bad and a new one starts. Returns the log."""
    try:
        log = json.loads(WD_HELD.read_text(encoding="utf-8"))
    except FileNotFoundError:
        log = {"days": [], "rows": {}}
    except ValueError:  # empty or cut off
        log = None
    if not (isinstance(log, dict) and isinstance(log.get("days", []), list) and isinstance(log.get("rows", {}), dict)):
        bad = WD_HELD.with_name(WD_HELD.name + ".bad")
        os.replace(WD_HELD, bad)
        print(f"held log {WD_HELD.name} could not be read, so it is kept as {bad.name} and a new log starts today")
        log = {"days": [], "rows": {}}
    log["days"] = sorted(set(log.get("days") or []) | {today.isoformat()})
    store = log.setdefault("rows", {})
    for r in rows:
        n = tracker.normalise_url(r["posting_url"])
        was = store.get(n) or {}
        store[n] = {
            "company": r["company"], "role": r["role"], "location": r["location"], "posted_date": r["posted_date"],
            "url": r["posting_url"], "first_seen": was.get("first_seen") or today.isoformat(), "last_seen": today.isoformat()}
    WD_HELD.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=WD_HELD.parent, prefix=f".{WD_HELD.name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)
    os.replace(tmp, WD_HELD)  # a kill part way leaves the last whole log
    return log


def run_boards(dry, today=None):
    today = today or dt.date.today()
    cfg = settings()
    urls, keys = tracked()
    seen = load_seen()
    store = seen.setdefault("seen", {})
    entries = read_boards()
    if not entries:
        print(f"no boards listed in {BOARDS}. Run: python3 scripts/find.py slugs")
        return 0
    wd_live = control("find.workday_live", bool)
    wd_held = not wd_live and any(e[0] == "workday" for e in entries)
    new, skipped, wd_boards, wd_dead = [], {}, 0, 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for (name, slug, company), jobs in ex.map(read_board, entries):
            if name == "workday":
                wd_boards += 1
                wd_dead += jobs is None
            for job in jobs or []:
                title, location, posted, url = job[:4]
                if not url:
                    continue
                n = tracker.normalise_url(url)
                keep, reason, fit, flags = judge(title, company, location, posted, cfg, today, ats.text_of(job))
                if not keep:
                    skipped[reason] = skipped.get(reason, 0) + 1
                    continue
                if n in urls or tracker.key(company, title) in keys or n in store or url in store:
                    skipped["already tracked or seen"] = skipped.get("already tracked or seen", 0) + 1
                    continue
                urls.add(n)
                new.append({"company": company, "role": " ".join((title or "").split()), "location": (location or "").strip(),
                            "posting_url": url, "posted_date": str(day(posted) or ""), "fit": fit,
                            "flags": flags, "found_via": f"boards ({name})",
                            "why_it_fits": f"{name} board, title matched [find] title_patterns" + (f". {reason}" if reason else "")})
    new.sort(key=lambda r: (r["fit"] != "High", -(day(r["posted_date"]) or dt.date.min).toordinal()))
    # While find.workday_live is false, Workday rows are held apart before the cap, so --dry lists what a real run lands.
    held = [] if wd_live else [r for r in new if r["found_via"] == "boards (workday)"]
    new = [r for r in new if wd_live or r["found_via"] != "boards (workday)"]
    # Radar holds one row a company and role, and radar-add skips a second, so a second posting of one role in this run
    # is skipped here, before the cap counts it. The first in the order above, High fit and then the newest, lands.
    lands = []
    for r in new:
        k = tracker.key(r["company"], r["role"])
        if k in keys:
            skipped["already tracked or seen"] = skipped.get("already tracked or seen", 0) + 1
            continue
        keys.add(k)
        lands.append(r)
    new = lands
    over = new[cfg["cap"]:]
    new = new[:cfg["cap"]]
    for r in new:
        print(f"{'would add' if dry else 'add'}: {r['fit']:<6} {r['company']} | {r['role']} | {r['location']} | {r['posting_url']}"
              + (f" | {r['flags']}" if r["flags"] else ""))
        if not dry:
            tracker.cmd_radar_add([f"{k}={v}" for k, v in r.items() if v])
            store[tracker.normalise_url(r["posting_url"])] = {
                "title": r["role"], "company": r["company"], "url": r["posting_url"], "first_seen": today.isoformat(),
                "fit": r["fit"].lower(), "status": "radar", "source": r["found_via"], "location": r["location"]}
    if not dry and new:
        SEEN.parent.mkdir(parents=True, exist_ok=True)
        SEEN.write_text(json.dumps(seen, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in held[:cfg["cap"]]:
        print(f"held (workday off): {r['fit']} {r['company']} | {r['role']} | {r['location']} | {r['posting_url']}")
    wd_note = f", {len(held)} held from workday boards while find.workday_live is false" if wd_held else ""
    if wd_held and wd_dead:
        wd_note += f", {wd_dead} of {wd_boards} workday boards did not answer"
    # A day goes in the held log only when a Workday board answered, so its days are days the boards were read.
    if wd_held and not dry and wd_dead < wd_boards:
        log = hold(held, today)
        first = sum(1 for r in held if log["rows"][tracker.normalise_url(r["posting_url"])]["first_seen"] == today.isoformat())
        wd_note += f", {first} first seen today, {len(log['rows'])} distinct over {len(log['days'])} days since {log['days'][0]}"
    back = sum(1 for r in new if r["why_it_fits"].endswith(BACK))
    print(f"boards: {len(entries)} boards, {len(new)} new" + (" (dry run, nothing written)" if dry else "")
          + (f", {back} of them listed only in US places with no US requirement in the posting" if back else "")
          + wd_note
          + (f", {len(over)} over find.cap_per_run wait for the next run" if over else "")
          + "".join(f", {v} {k}" for k, v in sorted(skipped.items())))
    return 0


def cmd_run(args):
    """Run the channels named, or those find.channels holds. A name find.channels holds that no channel has
    (controls.py refuses one, a hand edit could leave one) stops the run only after every known channel ran."""
    dry = "--dry" in args
    names = [a for a in args if a != "--dry"]
    on = control("find.channels", list)
    unknown = [str(n) for n in names or on if n not in CHANNELS]
    if names and unknown:
        sys.exit(f"unknown channel {unknown[0]}. Known: {', '.join(CHANNELS)}")
    for name in names or on:
        ch = CHANNELS.get(name)
        if not ch:
            continue  # named at the end, after the channels that run
        if ch["signin"]:
            print(f"{name}: needs his sign-in, so it runs in a chat with Chrome open when he presses {ch['press']}, not here")
            continue
        if name not in on and not names:
            continue
        run_boards(dry)
    if unknown:
        sys.exit(f"unknown channel {unknown[0]} in find.channels, so it did not run. Known: {', '.join(CHANNELS)}")
    return 0


def cmd_channels(_):
    """Each channel, on or off, where it runs and what it reads. A name find.channels holds that no channel has (a
    hand edit could leave one, controls.py check refuses it) shows after them in the same columns, and the listing
    then returns 1, as run and check fail on it (T27 session 4, B4)."""
    on = control("find.channels", list)
    for name, ch in CHANNELS.items():
        state = "on" if name in on else "off"
        where = "a press, in a chat with Chrome" if ch["signin"] else "find.py, no sign-in"
        what = f"{ch['what']}, read when he presses {ch['press']}" if ch["signin"] else ch["what"]
        print(f"{name:<15} {state:<4} {where:<30} {what}")
    stray = [str(n) for n in on if n not in CHANNELS]
    for name in stray:
        print(f"{name:<15} {'on':<4} {'no such channel':<30} run stops on it after the others ran. Known: {', '.join(CHANNELS)}")
    return 1 if stray else 0


def cmd_slugs(_):
    """Add every public board found in tracker URLs to config/boards/<ats>.txt. Lines already there stay."""
    wb = tracker.load()
    found = {}
    for sheet in ("Pipeline", "Radar", "Archive"):
        for d in tracker.rows(wb[sheet]):
            for c in ("posting_url", "apply_url"):
                url = d.get(c)
                if not url or not str(url).startswith("http"):
                    continue
                name, slug, _ = ats.detect(str(url))
                if name in BOARD_READERS and slug:
                    found.setdefault(name, {}).setdefault(slug, tracker.one_line(d.get("company")))
    BOARDS.mkdir(parents=True, exist_ok=True)
    for name, slugs in sorted(found.items()):
        f = BOARDS / f"{name}.txt"
        lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else [
            f"# {name} boards for scripts/find.py: one slug per line, \"slug | Company\" when the name differs."]
        have = {l.partition("|")[0].strip().lower() for l in lines if l.strip() and not l.startswith("#")}
        added = [f"{s} | {co}" if co and co != s else s
                 for s, co in sorted(slugs.items(), key=lambda x: x[0].lower()) if s.lower() not in have]
        f.write_text("\n".join(lines + added) + "\n", encoding="utf-8")
        print(f"{name}: {len(added)} added, {len(have) + len(added)} in {f.name}")
    return 0


def cmd_radar(_, today=None):
    today = today or dt.date.today()
    stale_days = control("find.radar_stale_days", int)
    wb = tracker.load()
    fresh, stale = [], 0
    for d in tracker.rows(wb["Radar"]):
        if d.get("decision"):
            continue
        found = tracker.parse_date(d.get("date_found"))
        if isinstance(found, dt.datetime):
            found = found.date()
        if isinstance(found, dt.date) and (today - found).days > stale_days:
            stale += 1
            continue
        fresh.append(d)
    order = {"High": 0, "Medium": 1, "Low": 2}
    for d in sorted(fresh, key=lambda d: (order.get(str(d.get("fit")), 3), str(d.get("date_found")))):
        print(f"{d.get('radar_id'):<6} {str(d.get('fit') or ''):<6} {tracker.one_line(d.get('company'))} | "
              f"{tracker.one_line(d.get('role'))} | {tracker.one_line(d.get('location'))}"
              + (f" | {tracker.one_line(d.get('flags'), 60)}" if d.get("flags") else ""))
    print(f"{len(fresh)} open, {stale} stale (older than {stale_days} days with no decision, kept as a record)")
    return 0


def tracked_row(url):
    """(id, sheet, company, role) of the first row whose posting or apply link is this posting, or None."""
    wb = tracker.load()
    for sheet, idcol in (("Pipeline", "id"), ("Radar", "radar_id"), ("Archive", "id")):
        for d in tracker.rows(wb[sheet]):
            if any(d.get(c) and tracker.same_job(url, str(d[c])) for c in ("posting_url", "apply_url")):
                return d.get(idcol), sheet, tracker.one_line(d.get("company"), 60), tracker.one_line(d.get("role"), 80)
    return None


def words_of(part):
    """The words a path part or a host label names: acme-ai_labs gives Acme Ai Labs. Ids and numbers name nothing."""
    part = re.sub(ats.UUID, "", urllib.parse.unquote(part or ""))
    words = [w for w in re.split(r"[-_+.\s]+", part) if w and not re.search(r"\d", w) and len(w) > 1]
    return " ".join(w.capitalize() if w.islower() else w for w in words)


def named_by_link(url):
    """(company, role) from the link alone: the ATS slug or the site's name, and the last words of the path."""
    _, slug, _ = ats.detect(url)
    host = urllib.parse.urlsplit(url).hostname or ""
    company = words_of(slug or (ats.host_slugs(url) or [host])[0]) or host
    path = [p for p in urllib.parse.urlsplit(url).path.split("/") if p]
    role = next((w for w in (words_of(p) for p in reversed(path)) if w and w.lower() not in
                 {"jobs", "job", "careers", "positions", "apply", "view", "o", "j", company.lower()}), "")
    return company, role or "Role named at the link"


def cmd_add(args, fetch=None):
    if len(args) != 1:
        print("add takes one link, such as find.py add https://jobs.example.com/role", file=sys.stderr)
        return 2
    url = args[0]
    if not URL.fullmatch(url):
        print("Not added: that is not an https link this takes.", file=sys.stderr)
        return 1
    t = tracked_row(url)
    if t:
        print(f"Already tracked: {t[0]} {t[1]} {t[2]} | {t[3]}")
        print(f"{t[2]} is tracked already, so nothing was added.")
        return 0
    fetch = fetch or ats.fetch_posting
    failed = ""
    try:
        with ats.budget():
            p = fetch(url)
    except Exception as e:  # a link that does not load still lands, with what the link names
        p, failed = {}, tracker.one_line(str(e) or type(e).__name__, 120)
    company, role = named_by_link(url)
    company = tracker.one_line(p.get("company"), 80) or company
    role = tracker.one_line(p.get("title"), 120) or role
    if tracker.key(company, role) in tracker.all_keys(tracker.load()):
        print(f"Already tracked: {company} | {role}")
        print(f"{company} is tracked already, so nothing was added.")
        return 0
    cfg = settings()
    flags = value_flags(f"{company} {role}", cfg)[0]  # he added it himself, so a skip lands with its flag
    why = "You added it on the control page."
    if failed:
        why += " The posting did not load, so company and role are what the link names."
        print(f"The posting did not load ({failed}), so the row holds the link and what the link names.")
    row = {"company": company, "role": role, "location": tracker.one_line(p.get("location"), 80),
           "posting_url": url, "posted_date": str(day(p.get("posted")) or ""),
           "fit": "High" if cfg["high"].search(role) else "Medium", "flags": flags, "found_via": "page", "why_it_fits": why}
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        tracker.cmd_radar_add([f"{k}={v}" for k, v in row.items() if v])
    m = re.search(r"radar (R\d+):", out.getvalue())
    if not m:
        print(f"Already tracked: {company} | {role}")
        print(f"{company} is tracked already, so nothing was added.")
        return 0
    print(f"Added {m.group(1)}: {company} | {role}")
    print(f"Saved {company} for later, under To decide.")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmds = {"run": cmd_run, "channels": cmd_channels, "slugs": cmd_slugs, "radar": cmd_radar, "add": cmd_add}
    if not argv or argv[0] not in cmds:
        print(__doc__)
        return 2
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
