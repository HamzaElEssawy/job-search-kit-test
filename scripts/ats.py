#!/usr/bin/env python3
"""Public ATS tools: sweep boards, fetch one posting, tier apply links.

Usage:
  python3 scripts/ats.py board <slug_file> [all]
      Probe the public boards of Greenhouse, Lever, Ashby, Workable, Recruitee,
      SmartRecruiters, Personio, Teamtailor and Workday for each slug in the file and
      print product roles in Benelux or remote Europe. A Workday slug is
      tenant.wdN/site, read through its CXS JSON with two search texts. A place kept only by
      the word remote, where every place it names matches find.remote_outside, is dropped
      when the posting text the board sent says the role must be in the US, by
      find.remote_outside_text, or when the board sent no text. "all" drops the
      location filter for one run, find.board_location_filter = false in
      config/controls.toml drops it for every run. The old form "ats.py <slug_file> [all]" still works.
  python3 scripts/ats.py fetch <url>
      Print one posting as plain text: title, company, location, then the
      description. A known ATS URL goes to its public API, a LinkedIn job to
      the guest job page, anything else to a plain GET and then Jina Reader.
      Exit 1 with a one-line reason when nothing usable comes back, or when
      the posting is closed (HTTP 404, a not-found notice, or a redirect up
      to the board). A board URL with no job in it is not a posting either.
  python3 scripts/ats.py tier <url> [<url> ...]
  python3 scripts/ats.py tier -        (URLs from stdin, one per line)
      Follow redirects and print one line per URL:
      tier | ats | final host | url | signal that decided
      green: public ATS (Ashby, Greenhouse, Lever, Workable, Teamtailor,
      Recruitee, SmartRecruiters, Personio). amber: Phenom, LinkedIn, unknown.
      red: account wall (Workday, SuccessFactors, iCIMS, Avature, Oracle,
      Eightfold, UKG, Taleo). The last line lists the distinct final hosts.

Bad arguments print this usage and exit 2. Each request stops after about
15 s, and all the requests for one URL stop after about 20 s in total, even
when a server drips its answer. Stdlib only.
"""
import json, re, sys, urllib.request, concurrent.futures as cf
import datetime, email.utils, html, os, urllib.error, urllib.parse, http.cookiejar as cookiejar, xml.etree.ElementTree as ET
import threading, time
from collections import namedtuple
from contextlib import contextmanager
from html.parser import HTMLParser

from controls import get as control  # config/controls.toml holds every switch

# Board filters live in [find] of config/controls.toml, shared with scripts/find.py.
PROD = re.compile("|".join(control("find.title_patterns", list)), re.I)
EXCL = re.compile("|".join(control("find.title_exclude", list)) or "(?!)", re.I)  # an empty list drops no title
GEO = re.compile("|".join(control("find.locations", list)), re.I)


def outside_rx():
    """find.remote_outside as one pattern of whole words. An empty list matches nothing, so it drops nothing.
    A pattern that matches any word, such as the typo foo|, is left out, so one typo cannot drop every remote-only role."""
    names = [n for n in control("find.remote_outside", list) if not re.search(rf"\b(?:{n})\b", "zqxjk")]
    return re.compile(rf"\b(?:{'|'.join(names)})\b" if names else "(?!)", re.I)


REMOTE_OUTSIDE = outside_rx()


# How a place cell splits into the places it names. A comma list is read inside a part, by names_only_outside.
PLACE_PARTS = re.compile(r"[/;|&+\u2013\u2014\u00b7\u2022]|\b(?:or|and)\b|\s-\s", re.I)
PLACE_SPLIT = re.compile(f"({PLACE_PARTS.pattern})", re.I)  # the same split, with what it splits at kept between the parts
NOT_A_PLACE = re.compile(r"remote|friendly|hybrid|travel|required|nationwide|\b(?:full|part)[- ]?time\b|\bcontract\b|\bfirst\b|\bonly\b|[\W\d_]", re.I)
PLACE_EXCEPTED = re.compile(r"\b(?:except|excluding|outside)\b[^/;|]*|\b(?:non|ex|not(?: in)?(?: the)?)[- ]+(?:U\.?S\.?A?\b|united states|america)[^/;|]*", re.I)
# Words about the role and not where it is: a bracket on HQ, hours, time zones or a preference, HQ X, US hours, join us.
PLACE_NOTE = re.compile(r"\([^)]*\b(?:HQ|headquarter\w*|hours|time ?zones?|preferred)\b[^)]*\)|\bHQ\b[^,/;|)]*"
                        r"|\bU\.?S\.?A?\b[^,/;|()]*\b(?:hours|time ?zones?)\b[^,/;|()]*|\b(?:join|contact|with|about) us\b", re.I)
PLACE_EVERYWHERE = re.compile(r"\b(?:worldwide|global)\b", re.I)
# An unspaced hyphen may split two places. These words beside one are not a place: US-based, US-East, full-time, on-site.
PLACE_HYPHEN = re.compile(r"(?<=[\w.])-(?=\w)")
HYPHEN_NOTE = re.compile(r"\b(?:based|wide|full|part|time|on|site|in|office|from|home|east|west|north|south|central|coast)\b", re.I)
US_COUNTRY = re.compile(r"\bU\.?S\.?A?\b|\bunited states\b", re.I)
US_STATE_CODE = re.compile(r"AL|AK|AZ|AR|CA|CO|CT|DC|DE|FL|GA|HI|IA|ID|IL|IN|KS|KY|LA|MA|MD|ME|MI|MN|MO|MS|MT|NC|ND|NE|NH|NJ|NM|NV|NY|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VA|VT|WA|WI|WV|WY")
# The US as a whole piece of a place: US, U.S.A., United States of America.
US_NAME = re.compile(r"U\.?S\.?A?\.?|united states(?: of america)?", re.I)
# The country, a spaced dash, then a city and its state code, as the job sites of large employers name a US office:
# USA - Chicago, IL, West Adams St. That dash joins the city to its country, so it reads as a comma and splits no places.
US_DASH = re.compile(r"(?i:\b(U\.?S\.?A?\.?|united states(?: of america)?))\s+[-\u2013\u2014]\s+(?=[^,/;|]+,\s*(?:"
                     + US_STATE_CODE.pattern + r")\b)")
# A street's name names no place: 17 Avenue de l'Europe is in France and Dublin Road in Belfast. The street word comes
# first in French, with the name after it, and last in English. An avenue with a name after it is the French one, so
# Bruxelles Avenue Marnix keeps Bruxelles.
STREET = re.compile(r"\b(?:avenue|rue|boulevard|chauss[ée]e|all[ée]e|quai|place)\s+(?:(?:de|du|des|la|le|les)\s+|[dl]['\u2019]\s*)*[\w-]+"
                    r"|\b[^\W\d_][\w'-]*\s+(?:street|road|drive|lane|(?:avenue|boulevard)\b(?!\s+[^\W\d_]))\b", re.I)


def state_code(piece):
    return US_STATE_CODE.fullmatch(NOT_A_PLACE.sub("", piece))


def piece_only_outside(piece, outside):
    """One comma piece is outside, and so is every place an unspaced hyphen joins in it: USA-Germany is not, US-based is.
    A state code in the chain makes it one place, so US-CA-Menlo Park is US. Remote and the words in HYPHEN_NOTE name no place."""
    links = PLACE_HYPHEN.split(piece)
    if any(state_code(x) for x in links):
        return outside.search(piece)
    places = [x for x in links if NOT_A_PLACE.sub("", HYPHEN_NOTE.sub("", x))]
    return all(outside.search(x) for x in places or [piece])


def us_address(pieces):
    """A comma list that opens on the US and holds a state code beside a name is one address in the US, as the job sites
    of large employers write an office: US, CA, Santa Clara, and USA, Chicago, IL, West Adams St once its dash reads as a
    comma. A code beside a code is a list of countries, so US, CA, UK is not one."""
    if len(pieces) < 3 or not US_NAME.fullmatch(pieces[0].strip()):
        return False
    a, b = pieces[1], pieces[2]
    named_a, named_b = (re.search("[a-z]", NOT_A_PLACE.sub("", p)) for p in (a, b))
    return bool(state_code(a) and named_b or state_code(b) and named_a)


def names_only_outside(part, outside):
    """Every place in one part's comma list is outside. A state code removes only itself, so Boston, MA is Boston and
    Dubai, New York, NY still names Dubai. With the country after it, it also vouches for the place before it, so Menlo Park, CA, USA is USA.
    An address that opens on the US is the US when the list holds the country, so US, CA, Santa Clara is."""
    pieces = [p for p in part.split(",") if NOT_A_PLACE.sub("", p)]
    if us_address(pieces):
        return bool(outside.search(pieces[0]))
    places = [p for i, p in enumerate(pieces) if not state_code(p)
              and not (i + 2 < len(pieces) and state_code(pieces[i + 1]) and US_COUNTRY.search(pieces[i + 2]))] or pieces
    return all(piece_only_outside(p, outside) for p in places)


def tidy(place):
    """A place cell without what names no place: an exception such as except US, a note such as HQ or US hours, and
    United, States written as two pieces."""
    return re.sub(r"\bunited,\s*states\b", "United States", PLACE_NOTE.sub(" ", PLACE_EXCEPTED.sub(" ", place)), flags=re.I)


def place_words(place, geo=GEO, outside=REMOTE_OUTSIDE):
    """The words of a place cell that the places kept are read in. A street's name is left out, so 17 Avenue de l'Europe
    is not Europe. So is a kept place named inside a part read as in the US, so US-CA-Dublin is not Dublin, unless
    find.remote_outside names that place too. The word remote stays, so a remote role in the US is still read by its posting."""
    out = []
    for i, part in enumerate(PLACE_SPLIT.split(US_DASH.sub(r"\1, ", STREET.sub(" ", place or "")))):
        if i % 2 == 0 and NOT_A_PLACE.sub("", part) and names_only_outside(tidy(part), outside):
            part = geo.sub(lambda m: m.group(0) if not m.group(0).strip() or re.fullmatch("remote", m.group(0), re.I)
                           or outside.search(m.group(0)) else " ", part)
        out.append(part)
    return "".join(out)


def remote_elsewhere(place, geo=GEO, outside=REMOTE_OUTSIDE):
    """For a place that passed the place filter: the word remote was its only kept match, and every place it names is on find.remote_outside.
    A bare Remote names no place, so San Francisco / Remote counts as San Francisco. Words set off by a space alone are one part,
    so Remote US Germany counts as US, since nothing tells it from Remote US freight brokerage. Nationwide names no place,
    so Remote - USA - Nationwide is the US."""
    place = place or ""
    if geo.search(re.sub("remote", " ", place_words(place, geo, outside), flags=re.I)) or PLACE_EVERYWHERE.search(place):
        return False
    parts = [p for p in PLACE_PARTS.split(US_DASH.sub(r"\1, ", tidy(place))) if NOT_A_PLACE.sub("", p)]
    return bool(parts) and all(names_only_outside(p, outside) for p in parts)


def need_patterns():
    """find.remote_outside_text, each pattern compiled on its own, case and line blind. A pattern that matches any text,
    such as the typo foo|, is left out, so one typo cannot drop every remote US role. An empty list drops none."""
    out = []
    for n in control("find.remote_outside_text", list):
        rx = re.compile(n, re.I | re.M)
        if not rx.search("zqxjk"):
            out.append(rx)
    return out


# A sentence ends at a stop before a capital or at a line break, so U.S. citizens stays one sentence.
SENTENCE_END = re.compile(r"[.!?](?=\s+[A-Z])|\n")


def posting_text(raw):
    """Plain text, one paragraph or bullet a line, from what a board sends as a posting's text: HTML, HTML sent
    entity-escaped, or plain."""
    raw = html.unescape(raw or "")
    text = html_to_text(raw) if re.search(r"<[A-Za-z/!]", raw) else raw
    lines = (WS.sub(" ", ln).strip() for ln in text.splitlines())
    return "\n".join(ln for ln in lines if ln)


def us_required(raw, need=None, geo=GEO, outside=REMOTE_OUTSIDE):
    """The sentence of a posting's text that says the role must be in the US, by find.remote_outside_text, or "".
    A pattern with a group names a place, such as This role is based in San Francisco, CA. It counts only when
    every place the group names is on find.remote_outside, read as the place cell is, so based in London does not."""
    text = posting_text(raw)
    for rx in need_patterns() if need is None else need:
        for m in rx.finditer(text):
            if rx.groups and not remote_elsewhere(m.group(1) or "", geo, outside):
                continue
            start = max([e.end() for e in SENTENCE_END.finditer(text, 0, m.start())] or [0])
            end = SENTENCE_END.search(text, m.end())
            return text[start:end.end() if end else len(text)].strip()[:300]
    return ""


def remote_us(place, text=None, geo=GEO, outside=REMOTE_OUTSIDE, need=None):
    """How the US remote rule reads one role that passed the place filter, as (verdict, sentence).
    "" it does not apply, since a place of its own is kept or a place it names is off find.remote_outside.
    "place" every place it names is on the list and the board sent no posting text, so it drops on its places.
    "posting" every place is on the list and the sentence given of its posting says it must be in the US, so it drops.
    "back" every place is on the list, but its posting says no such thing, so it lands."""
    if not remote_elsewhere(place, geo, outside):
        return "", ""
    if text is None or not posting_text(text):
        return "place", ""
    said = us_required(text, need, geo, outside)
    return ("posting", said) if said else ("back", "")


class Job(tuple):
    """One role a board reader returns: (title, place, posted, url), equal to that plain tuple, with the posting
    text the board already sent in the same answer on .text, HTML or plain. None when the board sends none."""

    def __new__(cls, title, place, posted, url, text=None):
        job = super().__new__(cls, (title, place, posted, url))
        job.text = text
        return job


def text_of(job):
    """The posting text a reader sent with one role, or None, also for a plain tuple."""
    return getattr(job, "text", None)


def get(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return None

# Each reader returns Job rows: the posting text rides along when the board sends it in the same answer.
# Greenhouse and Workable send it when asked in that one request. SmartRecruiters sends none.

def gh(slug):
    t = get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    return [Job(j["title"], (j.get("location") or {}).get("name", ""), (j.get("updated_at") or "")[:10], j.get("absolute_url"), j.get("content"))
            for j in d.get("jobs", [])]

def lever(slug):
    t = get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    if not isinstance(d, list): return None
    import datetime
    out = []
    for j in d:
        c = j.get("categories", {})
        loc = c.get("location", "") or ""
        al = c.get("allLocations") or []
        if al: loc = " / ".join(al)
        ts = j.get("createdAt")
        dt = datetime.datetime.utcfromtimestamp(ts/1000).strftime("%Y-%m-%d") if ts else ""
        text = (j.get("description") or "") + "".join(f"<h3>{html.escape(l.get('text') or '')}</h3><ul>{l.get('content') or ''}</ul>"
                                                       for l in j.get("lists") or [] if isinstance(l, dict)) + (j.get("additional") or "")
        out.append(Job(j.get("text"), loc, dt, j.get("hostedUrl"), text))
    return out

def ashby(slug):
    t = get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    out = []
    for j in d.get("jobs", []):
        loc = j.get("location", "") or ""
        sec = [s.get("location", "") for s in (j.get("secondaryLocations") or [])]
        if sec: loc = loc + " / " + " / ".join(sec)
        if j.get("isRemote"): loc += " (remote)"
        out.append(Job(j.get("title"), loc, (j.get("publishedAt") or "")[:10], j.get("jobUrl"), j.get("descriptionHtml") or j.get("descriptionPlain")))
    return out

def workable(slug):
    import time
    t = get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
    if not t:
        time.sleep(3); t = get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    return [Job(j.get("title"), f"{j.get('city','')} {j.get('country','')}", j.get("published_on", ""), j.get("url"), j.get("description"))
            for j in d.get("jobs", [])]

def recruitee(slug):
    t = get(f"https://{slug}.recruitee.com/api/offers/")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    return [Job(j.get("title"), f"{j.get('city','')} {j.get('country','')} {'remote' if j.get('remote') else ''}", (j.get("published_at") or j.get("created_at") or "")[:10], j.get("careers_url"),
                "\n".join(x for x in (j.get("description"), j.get("requirements")) if isinstance(x, str)))
            for j in d.get("offers", [])]

def smartr(slug):
    t = get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100")
    if not t: return None
    try: d = json.loads(t)
    except Exception: return None
    if not d.get("content"): return None
    return [(j.get("name"), f"{j.get('location',{}).get('city','')} {j.get('location',{}).get('country','')}", (j.get("releasedDate") or "")[:10], f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}") for j in d.get("content", [])]

def personio(slug):
    out = []
    for dom in ("jobs.personio.de", "jobs.personio.com"):
        t = get(f"https://{slug}.{dom}/xml")
        if t and "<position>" in t:
            for m in re.finditer(r"<position>(.*?)</position>", t, re.S):
                b = m.group(1)
                g = lambda tag: (re.search(rf"<{tag}>(.*?)</{tag}>", b, re.S) or [None, ""])[1]
                out.append(Job(g("name"), g("office"), g("createdAt")[:10], f"https://{slug}.{dom}/job/{g('id')}",
                               re.sub(r"<!\[CDATA\[|\]\]>", "", g("jobDescriptions"))))
            return out
    return None

def teamtailor(slug):
    t = get(f"https://{slug}.teamtailor.com/jobs.rss")
    if not t or "<item>" not in t: return None
    out=[]
    for m in re.finditer(r"<item>(.*?)</item>", t, re.S):
        b=m.group(1)
        title=(re.search(r"<title>(.*?)</title>", b, re.S) or [None,""])[1]
        link=(re.search(r"<link>(.*?)</link>", b, re.S) or [None,""])[1]
        date=(re.search(r"<pubDate>(.*?)</pubDate>", b, re.S) or [None,""])[1]
        locs=" / ".join(re.findall(r"<tt:city>(.*?)</tt:city>", b)) + " " + " ".join(re.findall(r"<tt:country>(.*?)</tt:country>", b)) + " " + " ".join(re.findall(r"<remoteStatus>(.*?)</remoteStatus>", b))
        desc=(re.search(r"<description>(.*?)</description>", b, re.S) or [None,""])[1]
        out.append(Job(html_unescape(title), locs, date[:16], link, re.sub(r"<!\[CDATA\[|\]\]>", "", desc)))
    return out

import html as _h
html_unescape=_h.unescape

# Workday, ported in stdlib from kalil0321/ats-scrapers (MIT), src/ats_scrapers/scrapers/workday.py, cut down to two searches.
# A slug is tenant.wdN/site: the careers URL tenant.wdN.myworkdayjobs.com/site without its domain.
WD_SLUG = re.compile(r"([A-Za-z0-9-]+)\.(wd\d+)/([A-Za-z0-9_-]+)")
# Search texts keep the volume small. Banks in Benelux title many product roles Product Owner, so it is the second.
# Workday's search also matches plain Manager and Owner titles and ranks them among the product ones,
# so on a big board (DBS, OCBC) some product titles fall past the last page.
WD_SEARCH = ("product manager", "product owner")
WD_PAGE = 20     # Workday answers HTTP 400 to a bigger page
WD_PAGES = 5     # pages one search reads, so 100 rows a search at most
WD_DETAILS = 40  # detail reads one board makes, only for titles the sweep keeps. Kept titles past it wait.
WD_BUDGET = 60   # seconds one board may keep asking. Past it, it returns what it has, and kept titles with no detail wait.
WD_POSTED = re.compile(r"posted (today|yesterday|(\d+) days? ago)", re.I)
WD_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")

def wd_call(url, body=None, timeout=15):
    """One Workday CXS call: a POST of body as JSON, or a GET when there is none. The JSON answer, or None.
    It asks for English, since the posted text follows the language (Vandaag geplaatst in Dutch).
    An HTTP 429, 403 or 5xx is asked once more after 3 s, as workable() does."""
    for again in (True, False):
        try:
            req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={
                "User-Agent": "Mozilla/5.0", "Accept": "application/json", "Content-Type": "application/json", "Accept-Language": "en-US"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if not again or not (e.code in (403, 429) or e.code >= 500):
                return None
        except Exception:
            return None
        time.sleep(3)

def wd_posted(text, today=None):
    """The day from Workday's Posted N Days Ago. Posted 30+ Days Ago, or any other text, is no day."""
    m = WD_POSTED.fullmatch((text or "").strip())
    if not m:
        return ""
    word = m.group(1).lower()
    days = 0 if word == "today" else 1 if word == "yesterday" else int(m.group(2))
    return ((today or datetime.date.today()) - datetime.timedelta(days=days)).isoformat()

def wd_place(info, row):
    """Every place of one posting. The search gives a city or "2 Locations", the detail gives each place and the country."""
    place = info.get("location") or row.get("locationsText") or ""
    country = info.get("country") if isinstance(info.get("country"), dict) else {}
    country = country.get("descriptor") or ""
    if country and country.lower() not in place.lower():
        place = ", ".join(p for p in (place, country) if p)
    place = " / ".join(p for p in [place, *(info.get("additionalLocations") or [])] if isinstance(p, str) and p.strip())
    remote = info.get("remoteType") or row.get("remoteType") or ""
    if re.search("remote", remote, re.I) and not re.search("hybrid", remote, re.I) and not re.search("remote", place, re.I):
        place += " (remote)"
    return place

def workday(slug):
    """A Workday board through its CXS JSON: each WD_SEARCH text, at most WD_PAGES pages each, and a detail read for
    each title the sweep keeps, so all its places and its exact start day are there. A kept title is left out of this
    run when its detail fails, comes past WD_DETAILS or WD_BUDGET, or gives no day while its text gives none either.
    Other titles keep the search's place and posted text. A board that does not answer is None."""
    m = WD_SLUG.fullmatch(slug or "")
    if not m:
        return None
    tenant, wd, site = m.groups()
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    api = f"{host}/wday/cxs/{tenant}/{site}"
    end = time.monotonic() + WD_BUDGET
    rows, answered = {}, False
    for text in WD_SEARCH:
        total = 0
        for page in range(WD_PAGES):
            if answered and time.monotonic() >= end:
                break
            d = wd_call(f"{api}/jobs", {"appliedFacets": {}, "limit": WD_PAGE, "offset": page * WD_PAGE, "searchText": text})
            if not isinstance(d, dict):
                if not answered:
                    return None
                break
            answered = True
            if page == 0:
                total = d.get("total") or 0  # later pages may report another total, or 0
            got = d.get("jobPostings") or []
            for j in got:
                if isinstance(j, dict) and j.get("title") and j.get("externalPath"):
                    rows.setdefault(j["externalPath"], j)  # a row both searches find counts once
            if not got or (page + 1) * WD_PAGE >= total:
                break
    out, left, today = [], WD_DETAILS, datetime.date.today()
    for path, j in rows.items():
        info, posted = {}, wd_posted(j.get("postedOn"), today)
        if PROD.search(j["title"]) and not EXCL.search(j["title"]):
            # The search's place can be "2 Locations" and its text Posted 30+ Days Ago, so a kept title lands only
            # with its detail and a day. Without them it waits, and since nothing marks it seen the next run reads it again.
            if not left or time.monotonic() >= end:
                continue
            left -= 1
            d = wd_call(api + path)
            info = d.get("jobPostingInfo") if isinstance(d, dict) else None
            if not isinstance(info, dict) or not info:
                continue
            start = str(info.get("startDate") or "")[:10]
            posted = start if WD_DAY.fullmatch(start) else posted
            if not posted:
                continue
        out.append(Job(j["title"], wd_place(info, j), posted, f"{host}/{site}{path}", info.get("jobDescription") if info else None))
    return out

FUNCS = {"teamtailor": teamtailor, "gh": gh, "lever": lever, "ashby": ashby, "workable": workable, "recruitee": recruitee, "smartr": smartr, "personio": personio, "workday": workday}

def probe(slug):
    res = []
    for name, f in FUNCS.items():
        try:
            r = f(slug)
        except Exception:
            r = None
        if r is not None and len(r) > 0:
            res.append((name, r))
    return slug, res

def cmd_board(path, allgeo):
    with open(path, encoding="utf-8") as f:
        slugs = [s.strip() for s in f if s.strip() and not s.startswith("#")]
    need = need_patterns()
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for slug, res in ex.map(probe, slugs):
            if not res:
                print(f"## {slug}: no board found")
                continue
            for name, jobs in res:
                hits = [j for j in jobs if j[0] and PROD.search(j[0]) and not EXCL.search(j[0])
                        and (allgeo or (GEO.search(place_words(j[1], GEO, REMOTE_OUTSIDE))
                                        and remote_us(j[1], text_of(j), GEO, REMOTE_OUTSIDE, need)[0] in ("", "back")))]
                print(f"## {slug} [{name}] {len(jobs)} jobs, {len(hits)} product hits")
                for h in hits:
                    print(f"   - {h[0]} | {h[1]} | {h[2]} | {h[3]}")
    return 0

# ---------------------------------------------------------------------------
# HTTP: one helper for fetch and tier. Tests monkeypatch http_fetch.

TIMEOUT = 15          # seconds per request, wall clock, connect to last byte
PAGE_TIMEOUT = 10     # a plain page GET in fetch, so Jina Reader still has time after a silent site
JINA_TIMEOUT = 20     # Jina renders the page first, so it gets a little more
BUDGET = 20           # seconds for all the requests of one URL (one fetch, or one tier row)
PEEK = 600_000        # bytes read when tier looks at a page
MIN_TEXT = 500        # page text shorter than this goes to Jina Reader
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
JSON_ACCEPT = "application/json"
HTML_ACCEPT = "text/html,application/xhtml+xml,*/*;q=0.8"
TIMED_OUT = "timed out"

Resp = namedtuple("Resp", "status url text error ctype", defaults=("",))  # status 0 means no answer at all

_local = threading.local()  # the deadline of the URL this thread works on
_dead = set()               # hosts that timed out once. They are not asked again in this run.

@contextmanager
def budget(seconds=BUDGET):
    """Every request made inside shares one deadline, so one URL never runs past BUDGET seconds."""
    _local.deadline = time.monotonic() + seconds
    try:
        yield
    finally:
        _local.deadline = None

def textual(ctype):
    """True for a content type that holds text (HTML, JSON, XML, plain). A missing type counts as text."""
    ctype = (ctype or "").lower()
    return not ctype or ctype.startswith("text/") or ctype.endswith(("json", "xml", "javascript"))

def _decode(body, headers):
    cs = (headers.get_content_charset() if headers else None) or "utf-8"
    try:
        return body.decode(cs, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")

def split(url):
    """urlsplit that never raises. A broken URL such as https://[::1/job comes back empty."""
    try:
        u = urllib.parse.urlsplit(url)
        u.port  # a bad port raises here
        return u
    except ValueError:
        return urllib.parse.urlsplit("")

def bad_url(url):
    """The reason a URL cannot be requested, or an empty string when it can."""
    try:
        u = urllib.parse.urlsplit(url)
        u.port
    except ValueError as e:
        return f"not a valid URL ({e})"
    if u.scheme not in ("http", "https") or not u.hostname:
        return "not a web URL"
    return ""

def ascii_url(url):
    """Percent-encode non-ASCII path and query characters and IDNA-encode the host, so urllib accepts the URL."""
    if url.isascii():
        return url
    u = urllib.parse.urlsplit(url)
    host = u.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    netloc = host + (f":{u.port}" if u.port else "")
    safe = "/:@!$&'()*+,;=%~-._?#[]"
    return urllib.parse.urlunsplit((u.scheme, netloc, urllib.parse.quote(u.path, safe=safe),
                                    urllib.parse.quote(u.query, safe=safe), urllib.parse.quote(u.fragment, safe=safe)))

def _read(r, end, limit):
    """Read the body in small pieces and stop at the deadline, so a server that drips bytes cannot hold the run."""
    chunks, size = [], 0
    while size < limit:
        if time.monotonic() >= end:
            raise TimeoutError(TIMED_OUT)
        b = r.read1(min(65536, limit - size))
        if not b:
            break
        chunks.append(b)
        size += len(b)
    return b"".join(chunks)

def _timed_out(e):
    return isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)

def _request(rq, url, method, end, limit):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar.CookieJar()))
    try:
        with opener.open(rq, timeout=max(0.1, end - time.monotonic())) as r:
            ctype = r.headers.get_content_type() if r.headers else ""
            body = b"" if method == "HEAD" or not textual(ctype) else _read(r, end, limit)  # a PDF or image is not page text
            return Resp(r.status, r.geturl(), _decode(body, r.headers), "", ctype)
    except urllib.error.HTTPError as e:
        try:
            body = _read(e, end, min(limit, 2_000_000)) if method != "HEAD" else b""
        except Exception:
            body = b""
        ctype = e.headers.get_content_type() if e.headers else ""
        return Resp(e.code, e.geturl() or url, _decode(body, e.headers), f"HTTP {e.code}", ctype)
    except Exception as e:
        if _timed_out(e):
            return Resp(0, url, "", TIMED_OUT)
        reason = getattr(e, "reason", None) or e
        return Resp(0, url, "", str(reason)[:80] or type(e).__name__)

def http_fetch(url, method="GET", accept="*/*", timeout=TIMEOUT, limit=50_000_000):
    """One request that follows redirects and keeps cookies. Never raises, and never runs past
    its timeout or the deadline of the URL being worked on (see budget)."""
    try:
        rq = urllib.request.Request(ascii_url(url), method=method, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en-GB,en;q=0.9"})
    except ValueError as e:
        return Resp(0, url, "", str(e)[:80])
    host = rq.host.lower()
    if host in _dead:
        return Resp(0, url, "", f"{TIMED_OUT} earlier")
    own = time.monotonic() + timeout
    end = min(own, getattr(_local, "deadline", None) or own)
    left = end - time.monotonic()
    if left < 1:
        return Resp(0, url, "", "out of time")
    box = []
    worker = threading.Thread(target=lambda: box.append(_request(rq, url, method, end, limit)), daemon=True)
    worker.start()
    worker.join(left + 0.5)  # the wall-clock bound: a stuck socket is left behind in its daemon thread
    r = box[0] if box else Resp(0, url, "", TIMED_OUT)
    if r.error == TIMED_OUT and end == own:  # the host itself was silent, not the URL's budget running out
        _dead.add(host)
    return r

def load_json(r):
    if r.status != 200 or not r.text:
        return None
    try:
        return json.loads(r.text)
    except ValueError:
        return None

def norm_url(u):
    u = u.strip().strip("<>\"'")
    if u and not re.match(r"^[a-z][a-z0-9+.-]*://", u, re.I):
        u = "https://" + u
    return u

def dom(host, d):
    return host == d or host.endswith("." + d)

# ---------------------------------------------------------------------------
# HTML to plain text

SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head", "title", "nav", "footer", "iframe", "object", "select"}
LENIENT_SKIP = {"script", "style", "noscript", "svg", "template", "head", "title"}  # second pass when a skipped tag never closed
HEAD_TAGS = {"title", "meta", "link", "style", "script", "noscript", "base", "template"}  # anything else ends an unclosed <head>
CONTENT_TAGS = {"body", "main", "article"}  # these never sit inside head, nav or footer, so they end one left open
PARA_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table", "section", "article", "blockquote", "pre", "dl", "hr", "main", "header", "form", "figure"}
LINE_TAGS = {"div", "tr", "dt", "dd", "address", "caption", "figcaption", "summary", "details"}
WS = re.compile(r"\s+")

class _Text(HTMLParser):
    """Collects text. Block tags ask for line breaks, which are written lazily before the next text.
    Skipped tags sit on a stack, so an end tag closes whatever was left open inside it."""
    def __init__(self, skip_tags=SKIP_TAGS):
        super().__init__(convert_charrefs=True)
        self.skip_tags, self.stack = skip_tags, []
        self.out, self.nl, self.gap, self.bullet, self.li = [], 0, False, False, 0

    @property
    def skip(self):
        return bool(self.stack)

    def want(self, n):
        self.nl = max(self.nl, 1 if self.li and n > 1 else n)

    def handle_starttag(self, tag, attrs):
        if self.stack and self.stack[-1] == "head" and tag not in HEAD_TAGS:
            self.stack.pop()  # HTML5 lets authors leave out </head>
        if tag in CONTENT_TAGS:
            while self.stack and self.stack[-1] in ("head", "nav", "footer"):
                self.stack.pop()
        if tag in self.skip_tags:
            self.stack.append(tag)
        if self.skip:
            return
        if tag == "br":
            self.nl = min(self.nl + 1, 2)
        elif tag == "li":
            self.want(1); self.li += 1; self.bullet = True
        elif tag in PARA_TAGS:
            self.want(2)
        elif tag in LINE_TAGS:
            self.want(1)
        elif tag in ("td", "th"):
            self.gap = True

    def handle_endtag(self, tag):
        if tag in self.stack:
            del self.stack[len(self.stack) - 1 - self.stack[::-1].index(tag):]
            return
        if tag in self.skip_tags or self.skip:
            return
        if tag == "li":
            self.li = max(0, self.li - 1); self.want(1); self.bullet = False
        elif tag in PARA_TAGS:
            self.want(2)
        elif tag in LINE_TAGS:
            self.want(1)

    def handle_startendtag(self, tag, attrs):
        if tag not in self.skip_tags:
            self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        if self.stack == ["head"] and data.strip():
            self.stack.pop()  # text after an unclosed <head> belongs to the body
        if self.skip:
            return
        data = WS.sub(" ", data.replace("​", ""))
        if not data.strip():
            if data:
                self.gap = True
            return
        if self.out:
            if self.nl:
                self.out.append("\n" * self.nl)
            elif self.gap or data[0] == " ":
                self.out.append(" ")
        if self.bullet:
            self.out.append("- ")
            self.bullet = False
        self.out.append(data.strip())
        self.nl, self.gap = 0, data[-1] == " "

def _parse_text(s, skip_tags):
    p = _Text(skip_tags)
    try:
        p.feed(s)
        p.close()
    except Exception:
        pass
    lines = [ln.strip() for ln in "".join(p.out).split("\n")]
    text = "\n".join(ln for ln in lines if ln != "-")
    return re.sub(r"\n{3,}", "\n\n", text).strip(), p.stack

def html_to_text(s):
    """Strip tags, decode entities, keep paragraphs and bullets, tidy whitespace."""
    if not s:
        return ""
    text, left_open = _parse_text(s, SKIP_TAGS)
    if any(t not in LENIENT_SKIP for t in left_open):  # e.g. a <nav> never closed swallowed the rest of the page
        lenient, _ = _parse_text(s, LENIENT_SKIP)
        if len(lenient) > len(text):
            return lenient
    return text

def clean(s):
    """One line of text from an HTML snippet."""
    return WS.sub(" ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def page_title(page):
    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']*)', page, re.I) or re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    return clean(m.group(1)) if m else ""

# ---------------------------------------------------------------------------
# URL detection

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

def linkedin_id(url):
    """The numeric job id in a LinkedIn job URL, or None."""
    u = split(norm_url(url))
    if not dom((u.hostname or "").lower(), "linkedin.com"):
        return None
    q = urllib.parse.parse_qs(u.query)
    for k in ("currentJobId", "jobId"):
        if q.get(k) and q[k][0].isdigit():
            return q[k][0]
    m = re.search(r"/(?:jobs/view|jobPosting)/(?:externalApply/)?(?:[^/]*?-)?(\d{6,})(?=/|$)", u.path)
    return m.group(1) if m else None

def _after(parts, key):
    return parts[parts.index(key) + 1] if key in parts and parts.index(key) + 1 < len(parts) else None

def detect(url):
    """(ats, slug, job_id) for a posting URL. slug or job_id may be None. (None, None, None) when no ATS is known."""
    u = split(norm_url(url))
    host = (u.hostname or "").lower()
    parts = [urllib.parse.unquote(p) for p in u.path.split("/") if p]
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    at = lambda i: parts[i] if len(parts) > i else None
    first = lambda rx, s: (re.match(rx, s or "") or [None])[0]
    if dom(host, "linkedin.com"):
        return "linkedin", None, linkedin_id(url)
    if dom(host, "ashbyhq.com"):
        if host.startswith("api."):  # api.ashbyhq.com/posting-api/job-board/<org>
            return "ashby", _after(parts, "job-board"), q.get("ashby_jid")
        return "ashby", at(0), next((p for p in parts[1:] if re.fullmatch(UUID, p)), None) or q.get("ashby_jid")
    if "ashby_jid" in q:
        return "ashby", None, q["ashby_jid"]
    if dom(host, "greenhouse.io"):
        if "for" in q:  # embed/job_app?for=<slug>&token=<id>
            jid = q.get("token") or q.get("gh_jid")
            return "greenhouse", q["for"], jid if jid and jid.isdigit() else None
        if host.startswith("boards-api"):  # /v1/boards/<slug>/jobs/<id>
            slug, jid = _after(parts, "boards"), _after(parts, "jobs")
        else:
            slug, jid = at(0), (_after(parts, "jobs") or q.get("gh_jid"))
        return "greenhouse", slug, jid if jid and jid.isdigit() else None
    if "gh_jid" in q:
        return "greenhouse", None, q["gh_jid"] if q["gh_jid"].isdigit() else None
    if dom(host, "lever.co"):
        slug, jid = (at(2), at(3)) if host.startswith("api.") else (at(0), at(1))  # api: /v0/postings/<slug>/<id>
        return "lever", slug, jid if jid and re.fullmatch(UUID, jid) else None
    if dom(host, "workable.com"):
        sub = host.split(".")[0]
        if sub == "jobs":  # jobs.workable.com is an aggregator with its own ids
            return "workable", None, None
        slug = sub if sub not in ("apply", "www", "workable") else (None if at(0) in (None, "j", "api") else at(0))
        return "workable", slug, _after(parts, "j") or _after(parts, "view")
    if dom(host, "recruitee.com"):
        return "recruitee", host.split(".")[0], _after(parts, "o")
    if dom(host, "smartrecruiters.com"):
        if host.startswith("api."):  # /v1/companies/<c>/postings/<id>
            return "smartrecruiters", _after(parts, "companies"), _after(parts, "postings")
        return "smartrecruiters", at(0), first(r"\d{6,}", at(1))
    if dom(host, "teamtailor.com"):
        return "teamtailor", host.split(".")[0], first(r"\d+", _after(parts, "jobs"))
    if dom(host, "personio.de") or dom(host, "personio.com"):
        return "personio", host.split(".")[0], first(r"\d+", _after(parts, "job"))
    return None, None, None

def host_slugs(url):
    """Board slugs to try for a custom career domain, e.g. careers.acme.ai gives acme and acme.ai."""
    labels = [x for x in (split(url).hostname or "").lower().split(".") if x not in ("www", "careers", "career", "jobs", "join", "work")]
    if len(labels) >= 3 and labels[-2] in ("co", "com", "org", "net", "ac"):
        name, reg = labels[-3], ".".join(labels[-3:])
    elif len(labels) >= 2:
        name, reg = labels[-2], ".".join(labels[-2:])
    else:
        return labels
    return [name, reg]

def page_slugs(url, rx):
    r = http_fetch(url, accept=HTML_ACCEPT, timeout=PAGE_TIMEOUT, limit=PEEK)
    return list(dict.fromkeys(re.findall(rx, r.text or "")))

# ---------------------------------------------------------------------------
# Postings: each parser takes the API answer and returns a posting dict or None.

class NoPosting(Exception):
    """Nothing usable came back. The message is the one-line reason."""

class Closed(NoPosting):
    """The ATS answered, and the posting is not there."""

def posting(title, company, location, url, source, text, posted="", apply=""):
    return {"title": clean(title), "company": clean(company), "location": clean(location), "url": url or "",
            "source": source, "text": (text or "").strip(), "posted": posted or "", "apply": apply}

def _loc_tags(loc, tags):
    tags = [t for t in dict.fromkeys(tags) if t]
    return f"{loc} ({', '.join(tags)})" if tags else loc

def parse_ashby(board, jid, slug):
    for j in (board or {}).get("jobs", []):
        if str(j.get("id", "")).lower() == str(jid).lower():
            sec = [s.get("location", "") for s in (j.get("secondaryLocations") or []) if s.get("location")]
            loc = " / ".join([j.get("location") or ""] + sec)
            tags = [(j.get("workplaceType") or "").lower()]
            if j.get("isRemote") and "remote" not in tags:
                tags.append("remote")
            text = html_to_text(j.get("descriptionHtml") or "") or (j.get("descriptionPlain") or "")
            return posting(j.get("title"), slug, _loc_tags(loc, tags), j.get("jobUrl"), "ashby api", text, (j.get("publishedAt") or "")[:10])
    return None

def parse_greenhouse(job, slug):
    if not isinstance(job, dict) or not job.get("title"):
        return None
    text = html_to_text(html.unescape(job.get("content") or ""))  # the API sends the HTML entity-escaped
    return posting(job["title"], job.get("company_name") or slug, (job.get("location") or {}).get("name", ""),
                   job.get("absolute_url"), "greenhouse api", text, (job.get("first_published") or job.get("updated_at") or "")[:10])

def parse_lever(job, slug):
    if not isinstance(job, dict) or not job.get("text"):
        return None
    c = job.get("categories") or {}
    loc = " / ".join(c.get("allLocations") or []) or c.get("location") or ""
    wt = job.get("workplaceType") or ""
    body = job.get("description") or (job.get("opening", "") + job.get("descriptionBody", ""))
    for lst in job.get("lists") or []:
        body += f"<h3>{html.escape(lst.get('text') or '')}</h3><ul>{lst.get('content') or ''}</ul>"
    body += job.get("additional") or ""
    ts = job.get("createdAt")
    posted = datetime.datetime.fromtimestamp(ts / 1000, datetime.timezone.utc).strftime("%Y-%m-%d") if isinstance(ts, (int, float)) else ""
    text = html_to_text(body) or job.get("descriptionPlain") or ""
    return posting(job["text"], slug, _loc_tags(loc, [wt if wt != "unspecified" else ""]), job.get("hostedUrl"), "lever api", text, posted)

def parse_workable(job, slug):
    if not isinstance(job, dict) or not job.get("title"):
        return None
    l = job.get("location") or {}
    loc = ", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x)
    tags = [(job.get("workplace") or "").replace("_", "-"), "remote" if job.get("remote") else ""]
    body = job.get("description") or ""
    for head, key in (("Requirements", "requirements"), ("Benefits", "benefits")):
        if job.get(key):
            body += f"<h3>{head}</h3>{job[key]}"
    url = f"https://apply.workable.com/{slug}/j/{job.get('shortcode')}/" if slug and job.get("shortcode") else ""
    return posting(job["title"], slug, _loc_tags(loc, tags), url, "workable api", html_to_text(body), (job.get("published") or "")[:10])

def parse_recruitee(data, slug):
    o = (data or {}).get("offer") or {}
    if not o.get("title"):
        return None
    loc = o.get("location") or ", ".join(x for x in (o.get("city"), o.get("country")) if x)
    tags = ["remote" if o.get("remote") else "", "hybrid" if o.get("hybrid") else ""]
    text = html_to_text((o.get("description") or "") + "<p></p>" + (o.get("requirements") or ""))
    return posting(o["title"], o.get("company_name") or slug, _loc_tags(loc, tags), o.get("careers_url"), "recruitee api", text, (o.get("published_at") or "")[:10])

def parse_smartr(job, slug):
    if not isinstance(job, dict) or not job.get("name"):
        return None
    secs = (job.get("jobAd") or {}).get("sections") or {}
    body = ""
    for k in ("companyDescription", "jobDescription", "qualifications", "additionalInformation"):
        s = secs.get(k) or {}
        if s.get("text"):
            body += f"<h3>{html.escape(s.get('title') or '')}</h3>{s['text']}"
    l = job.get("location") or {}
    loc = l.get("fullLocation") or ", ".join(x for x in (l.get("city"), l.get("country")) if x)
    tags = ["remote" if l.get("remote") else "", "hybrid" if l.get("hybrid") else ""]
    return posting(job["name"], (job.get("company") or {}).get("name") or slug, _loc_tags(loc, tags), job.get("postingUrl"),
                   "smartrecruiters api", html_to_text(body), (job.get("releasedDate") or "")[:10])

def _tag(block, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", block, re.S)
    v = m.group(1) if m else ""
    return v[9:-3] if v.startswith("<![CDATA[") and v.endswith("]]>") else v

def parse_teamtailor(rss, jid):
    company = clean((re.search(r"<channel>\s*<title>(.*?)</title>", rss or "", re.S) or [None, ""])[1])
    for item in re.findall(r"<item>(.*?)</item>", rss or "", re.S):
        link = _tag(item, "link").strip()
        if re.search(rf"/jobs/{re.escape(str(jid))}(?:-|/|$)", link):
            locs = [html.unescape(x) for x in re.findall(r"<tt:name>(.*?)</tt:name>", item)]
            remote = _tag(item, "remoteStatus").strip()
            try:
                posted = email.utils.parsedate_to_datetime(_tag(item, "pubDate")).strftime("%Y-%m-%d")
            except Exception:
                posted = ""
            text = html_to_text(html.unescape(_tag(item, "description")))
            return posting(html.unescape(_tag(item, "title")), company, _loc_tags(" / ".join(locs), [remote if remote != "none" else ""]),
                           link, "teamtailor rss", text, posted)
    return None

def parse_personio(xml_text, jid, slug, url):
    try:
        root = ET.fromstring(xml_text)
    except (ET.ParseError, ValueError):
        return None
    for p in root.iter("position"):
        if (p.findtext("id") or "").strip() != str(jid):
            continue
        body = ""
        for d in p.iter("jobDescription"):
            body += f"<h3>{html.escape(d.findtext('name') or '')}</h3>{d.findtext('value') or ''}"
        text = html_to_text(body)
        if not text:
            return None  # an empty feed entry: the job page has the text
        offices = [o.text.strip() for o in p.iter("office") if o.text and o.text.strip()]
        return posting(p.findtext("name"), p.findtext("subcompany") or slug, " / ".join(dict.fromkeys(offices)), url,
                       "personio xml", text, (p.findtext("createdAt") or "")[:10])
    return None

def parse_linkedin(frag, jid):
    """The guest jobPosting fragment: top card, description, criteria and the apply type."""
    g = lambda rx: (re.search(rx, frag or "", re.S) or [None, ""])[1]
    title = clean(g(r"<h2[^>]*top-card-layout__title[^>]*>(.*?)</h2>")) or clean(g(r"<h1[^>]*top-card-layout__title[^>]*>(.*?)</h1>"))
    if not title:
        return None
    company = clean(g(r"topcard__org-name-link[^>]*>(.*?)</a>")) or clean(g(r'<span class="topcard__flavor">(.*?)</span>'))
    loc = clean(g(r'class="topcard__flavor topcard__flavor--bullet"[^>]*>(.*?)</span>'))
    desc = g(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>\s*<button') or g(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>')
    text = html_to_text(desc)
    heads = [clean(x) for x in re.findall(r'description__job-criteria-subheader[^>]*>(.*?)</h3>', frag, re.S)]
    vals = [clean(x) for x in re.findall(r'description__job-criteria-text[^>]*>(.*?)</span>', frag, re.S)]
    crit = "\n".join(f"{h}: {v}" for h, v in zip(heads, vals) if h and v)
    if crit:
        text = f"{text}\n\n{crit}".strip()
    apply = "Easy Apply" if "apply-link-onsite" in frag else "company site" if "apply-link-offsite" in frag else ""
    return posting(title, company, loc, f"https://www.linkedin.com/jobs/view/{jid}/", "linkedin guest api", text, apply=apply)

def _walk(x):
    if isinstance(x, list):
        for y in x:
            yield from _walk(y)
    elif isinstance(x, dict):
        yield x
        if "@graph" in x:
            yield from _walk(x["@graph"])

def _ld_place(loc):
    out = []
    for l in loc if isinstance(loc, list) else [loc]:
        if isinstance(l, str):
            out.append(l)
            continue
        a = (l or {}).get("address") or {}
        if isinstance(a, str):
            out.append(a)
            continue
        country = a.get("addressCountry")
        country = country.get("name", "") if isinstance(country, dict) else country
        out.append(", ".join(str(x) for x in (a.get("addressLocality"), a.get("addressRegion"), country) if x))
    return " / ".join(dict.fromkeys(x for x in out if x))

def parse_jsonld(page, url):
    """A schema.org JobPosting embedded in the page, or None."""
    for m in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page or "", re.S | re.I):
        try:
            data = json.loads(m.group(1).strip())
        except ValueError:
            continue
        for d in _walk(data):
            types = d.get("@type")
            if "JobPosting" not in (types if isinstance(types, list) else [types]):
                continue
            org = d.get("hiringOrganization")
            org = org.get("name", "") if isinstance(org, dict) else (org or "")
            desc = d.get("description") or ""
            if "&lt;" in desc:
                desc = html.unescape(desc)
            remote = "remote" if str(d.get("jobLocationType", "")).upper() == "TELECOMMUTE" else ""
            return posting(d.get("title") or "", org, _loc_tags(_ld_place(d.get("jobLocation")), [remote]), url,
                           "page json-ld", html_to_text(desc), str(d.get("datePosted") or "")[:10])
    return None

def _itemprop(page, name):
    """Inner HTML, or the content attribute, of the first element with itemprop=name."""
    m = re.search(rf"<(\w+)[^>]*\bitemprop=[\"']{name}[\"'][^>]*>", page, re.I)
    if not m:
        return ""
    tag, start = m.group(1).lower(), m.group(0)
    if tag == "meta" or start.endswith("/>"):
        c = re.search(r"\bcontent=[\"']([^\"']*)", start)
        return html.unescape(c.group(1)) if c else ""
    depth = 1
    for t in re.finditer(rf"<(/?){tag}\b[^>]*?(/?)>", page[m.end():], re.I):
        if t.group(1):
            depth -= 1
            if depth == 0:
                return page[m.end():m.end() + t.start()]
        elif not t.group(2):
            depth += 1
    return ""

def parse_microdata(page, url):
    """A schema.org JobPosting in microdata (SuccessFactors career sites use it), or None."""
    if not re.search(r"schema\.org/JobPosting", page or "", re.I):
        return None
    title = clean(_itemprop(page, "title"))
    text = html_to_text(_itemprop(page, "description"))
    if not title or len(text) < 200:
        return None
    places = re.findall(r"itemprop=[\"'](?:streetAddress|addressLocality)[\"'][^>]*content=[\"']([^\"']*)", page)
    posted = _itemprop(page, "datePosted")
    for fmt in ("%a %b %d %H:%M:%S %Z %Y", "%Y-%m-%d"):
        try:
            posted = datetime.datetime.strptime(posted[:10] if fmt == "%Y-%m-%d" else posted, fmt).strftime("%Y-%m-%d")
            break
        except ValueError:
            continue
    else:
        posted = ""
    return posting(title, clean(_itemprop(page, "hiringOrganization")), " / ".join(dict.fromkeys(html.unescape(p) for p in places)),
                   url, "page microdata", text, posted)

def parse_jina(text, url):
    title = (re.search(r"^Title:\s*(.*)$", text or "", re.M) or [None, ""])[1]
    m = re.search(r"^Markdown Content:\s*$", text or "", re.M)
    body = (text or "")[m.end():] if m else (text or "")
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", body)              # images
    body = re.sub(r"\[([^\]]*)\]\((?:[^()]|\([^)]*\))*\)", r"\1", body)  # links keep their text
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(ln.rstrip() for ln in body.split("\n"))).strip()
    if len(body) < 200:
        return None
    return posting(title, "", "", url, "jina reader", body)

# ---------------------------------------------------------------------------
# Fetchers: posting, None (try the page instead), or raise Closed.

def fetch_ashby(slug, jid, url):
    slugs = [slug] if slug else host_slugs(url) + page_slugs(url, r"jobs\.ashbyhq\.com/([A-Za-z0-9._-]+)")
    for s in dict.fromkeys(slugs):
        r = http_fetch(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(s)}", accept=JSON_ACCEPT)
        board = load_json(r)
        if board is None:
            if slug and r.status == 404:
                raise Closed(f"no Ashby board named {s}")
            continue
        p = parse_ashby(board, jid, s)
        if p:
            return p
        if slug:
            raise Closed(f"Ashby board {s} has no job {jid}, it is closed or the id is wrong")
    return None

def fetch_greenhouse(slug, jid, url):
    slugs = [slug] if slug else host_slugs(url) + page_slugs(url, r"greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([A-Za-z0-9_-]+)")
    for s in dict.fromkeys(x for x in slugs if x not in ("embed", "v1")):
        r = http_fetch(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(s)}/jobs/{jid}", accept=JSON_ACCEPT)
        p = parse_greenhouse(load_json(r), s)
        if p:
            return p
        if slug and r.status == 404:
            raise Closed(f"Greenhouse board {s} has no job {jid}, it is closed or the id is wrong")
    return None

def fetch_lever(slug, jid, url):
    hosts = ["api.eu.lever.co", "api.lever.co"] if ".eu." in url else ["api.lever.co", "api.eu.lever.co"]
    missing = 0
    for h in hosts:
        r = http_fetch(f"https://{h}/v0/postings/{urllib.parse.quote(slug)}/{jid}", accept=JSON_ACCEPT)
        p = parse_lever(load_json(r), slug)
        if p:
            return p
        missing += r.status == 404
    if missing == len(hosts):
        raise Closed(f"Lever has no posting {jid} for {slug}, it is closed or the id is wrong")
    return None

def fetch_workable(slug, jid, url):
    if not slug:  # apply.workable.com/j/<code> redirects to the account page on GET (HEAD answers 200 with no redirect)
        r = http_fetch(url, accept=HTML_ACCEPT, timeout=PAGE_TIMEOUT, limit=PEEK)
        slug = detect(r.url)[1] or (re.findall(r"apply\.workable\.com/([a-z0-9-]+)/j/", r.text or "") or [None])[0]
        if not slug:
            return None
    r = http_fetch(f"https://apply.workable.com/api/v2/accounts/{urllib.parse.quote(slug)}/jobs/{jid}", accept=JSON_ACCEPT)
    if r.status == 404:
        raise Closed(f"Workable account {slug} has no job {jid}, it is closed or the id is wrong")
    return parse_workable(load_json(r), slug)

def fetch_recruitee(slug, jid, url):
    host = split(url).hostname
    r = http_fetch(f"https://{host}/api/offers/{urllib.parse.quote(jid)}", accept=JSON_ACCEPT)
    if r.status == 404:
        raise Closed(f"Recruitee {slug} has no offer {jid}, it is closed or the slug is wrong")
    return parse_recruitee(load_json(r), slug)

def fetch_smartr(slug, jid, url):
    r = http_fetch(f"https://api.smartrecruiters.com/v1/companies/{urllib.parse.quote(slug)}/postings/{jid}", accept=JSON_ACCEPT)
    if r.status == 404:
        raise Closed(f"SmartRecruiters {slug} has no posting {jid}, it is closed or the id is wrong")
    return parse_smartr(load_json(r), slug)

def fetch_teamtailor(slug, jid, url):
    host = split(url).hostname
    r = http_fetch(f"https://{host}/jobs.rss", accept="application/rss+xml,application/xml,*/*")
    return parse_teamtailor(r.text, jid) if r.status == 200 else None

def fetch_personio(slug, jid, url):
    host = split(url).hostname
    r = http_fetch(f"https://{host}/xml?language=en", accept="application/xml,*/*")
    return parse_personio(r.text, jid, slug, url) if r.status == 200 else None

GONE = (404, 410)
NOT_FOUND = re.compile(  # what a soft 404 says: the site answers 200 and shows a missing-page or closed-job notice.
    # Postings say "until the position is filled" or "a job that doesn't exist yet", so those stay out.
    r"\b(?:page|job|position|posting|vacancy|offer)\b[^.\n]{0,40}\b(?:doesn't|does not|no longer) exists?\b(?! yet)"
    r"|\b(?:page|job|position|posting|vacancy|offer)\b[^.\n]{0,30}\bno longer (?:available|open)\b"
    r"|\bno longer accepting applications\b"
    r"|(?<!until the )(?<!until a )\b(?:job|position|posting|vacancy)\b[^.\n]{0,30}"
    r"\b(?:has been (?:filled|closed|removed)|has expired|is closed|was (?:filled|closed|removed))\b"
    r"|\bpage not found\b|\b404\b[^.\n]{0,20}\bnot found\b", re.I)
SOFT_404_MAX = 1500  # a notice is short. A long posting that mentions such a phrase is still a posting.

def closed_http(code):
    return Closed(f"the page answers HTTP {code}, the posting is closed or the URL is wrong")

def check_soft_404(p):
    """Raise Closed when a page or Jina text is a not-found or closed-job notice served with HTTP 200."""
    m = NOT_FOUND.search(p["title"]) or (len(p["text"]) < SOFT_404_MAX and NOT_FOUND.search(p["text"]))
    if m:
        raise Closed(f"the page says \"{WS.sub(' ', m.group(0)).replace(';', ',')}\", the posting is closed or the URL is wrong")
    return p

def fetch_linkedin(jid):
    """The guest API, then the job page's JSON-LD. No Jina here: for a missing job it reads LinkedIn's search page."""
    r = http_fetch(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{jid}", accept=HTML_ACCEPT)
    if r.status in GONE:
        raise Closed(f"LinkedIn has no job {jid}, it is closed or the id is wrong")
    p = parse_linkedin(r.text, jid) if r.status == 200 else None
    if p:
        return p
    view = f"https://www.linkedin.com/jobs/view/{jid}/"
    g = http_fetch(view, accept=HTML_ACCEPT, timeout=PAGE_TIMEOUT)
    if g.status in GONE:
        raise Closed(f"LinkedIn has no job {jid}, it is closed or the id is wrong")
    p = parse_jsonld(g.text, view) if g.status == 200 else None
    if p and p["title"]:
        return p
    why = r.error or ("unreadable" if r.status == 200 else str(r.status))
    raise NoPosting(f"LinkedIn guest page failed ({why}) and the job page holds no posting data")

def jina_error(text):
    """The HTTP code Jina Reader saw from the site, from its 'Warning: Target URL returned error 404' line, or 0."""
    m = re.search(r"^Warning: Target URL returned error (\d{3})", text or "", re.M)
    return int(m.group(1)) if m else 0

def fetch_jina(url):
    """(posting, "") or (None, reason). Raises Closed when Jina saw a 404 or 410 from the site."""
    r = http_fetch("https://r.jina.ai/" + url, accept="text/plain", timeout=JINA_TIMEOUT)
    if r.status != 200:
        return None, f"Jina Reader failed ({r.error or r.status})"
    code = jina_error(r.text)
    if code in GONE:
        raise closed_http(code)
    if code:
        return None, f"Jina Reader got HTTP {code} from the site"
    p = parse_jina(r.text, url)
    return (check_soft_404(p), "") if p else (None, "Jina Reader returned too little text")

def moved_up(orig, final):
    """True when a redirect left the posting for a parent page on the same site, e.g. /acme/jobs/123 to /acme.
    A parent that still carries an id (/job/123/title to /job/123) is the same posting."""
    a, b = split(orig), split(final)
    if (a.hostname or "").removeprefix("www.") != (b.hostname or "").removeprefix("www."):
        return False
    pa = [p for p in a.path.lower().split("/") if p]
    pb = [p for p in b.path.lower().split("/") if p]
    return len(pb) < len(pa) and pa[:len(pb)] == pb and not any(re.search(r"\d{4}", p) for p in pb)

def fetch_page(url):
    """Plain GET, then JSON-LD, microdata or page text, then Jina Reader.
    A 404 or 410, or a redirect up to a parent page, means the posting is closed."""
    r = http_fetch(url, accept=HTML_ACCEPT, timeout=PAGE_TIMEOUT)
    if r.status in GONE:
        raise closed_http(r.status)
    if r.status == 200 and moved_up(url, r.url):
        raise Closed(f"the URL redirects up to {r.url}, the posting is closed or the URL is wrong")
    if r.status == 200 and not textual(r.ctype):
        why = f"the page is {r.ctype}, not HTML"
    elif r.status == 200 and r.text:
        p = parse_jsonld(r.text, r.url)
        if p and len(p["text"]) >= 200:
            return p
        p = parse_microdata(r.text, r.url)
        if p:
            return p
        text = html_to_text(r.text)
        if len(text) >= MIN_TEXT:
            return check_soft_404(posting(page_title(r.text), "", "", r.url, "page text", text))
        why = f"page text too short ({len(text)} chars)"
    else:
        why = f"page fetch failed ({r.error or r.status})"
    p, jina_why = fetch_jina(url)
    if p:
        return p
    raise NoPosting(f"{why}, and {jina_why}")

API = {"ashby": fetch_ashby, "greenhouse": fetch_greenhouse, "lever": fetch_lever, "workable": fetch_workable,
       "recruitee": fetch_recruitee, "smartrecruiters": fetch_smartr, "teamtailor": fetch_teamtailor, "personio": fetch_personio}
ATS_NAMES = {"smartrecruiters": "SmartRecruiters"}
BOARD_PARTS = {"jobs", "job", "o", "j", "embed", "job_board", "v0", "v1", "boards", "postings", "companies", "posting-api", "job-board"}

def is_board(url, slug):
    """True when an ATS URL names a board and no posting, e.g. jobs.ashbyhq.com/mistral.ai or acme.teamtailor.com/jobs."""
    parts = [urllib.parse.unquote(p).lower() for p in split(url).path.split("/") if p]
    return all(p == slug.lower() or p in BOARD_PARTS for p in parts)

def fetch_posting(url):
    url = norm_url(url)
    bad = bad_url(url)
    if bad:
        raise NoPosting(bad)
    ats, slug, jid = detect(url)
    if ats == "linkedin":
        if jid:
            return fetch_linkedin(jid)
        if "/jobs" in split(url).path:
            raise NoPosting("no job id in this LinkedIn URL, pass a jobs/view link or one with currentJobId")
    elif ats in API and jid:
        p = API[ats](slug, jid, url)
        if p:
            return p
    elif ats in API and slug and is_board(url, slug):
        raise NoPosting(f"this is the {ATS_NAMES.get(ats, ats.capitalize())} board of {slug}, not one posting")
    return fetch_page(url)

def render(p):
    lines = [f"Title: {p['title'] or 'unknown'}", f"Company: {p['company'] or 'unknown'}", f"Location: {p['location'] or 'unknown'}"]
    if p.get("posted"):
        lines.append(f"Posted: {p['posted']}")
    if p.get("apply"):
        lines.append(f"Apply: {p['apply']}")
    lines += [f"URL: {p['url']}", f"Source: {p['source']}", "", p["text"]]
    return "\n".join(lines)

def cmd_fetch(url):
    try:
        with budget():
            p = fetch_posting(url)
    except NoPosting as e:
        print(f"fetch failed: {e}", file=sys.stderr)
        return 1
    print(render(p))
    return 0

# ---------------------------------------------------------------------------
# Tier: green means Claude can submit, amber means one step from the candidate, red means an account wall.

GREEN, AMBER, RED = "green", "amber", "red"
LINKEDIN = "linkedin, check Easy Apply"
HOST_RULES = [  # (host regex, tier, ats)
    (r"(?:^|\.)(?:myworkdayjobs\.com|myworkdaysite\.com|myworkday\.com)$|workdayjobs", RED, "workday"),
    (r"(?:^|\.)(?:successfactors\.(?:com|eu)|sapsf\.[a-z.]+)$|^jobs\.sap\.com$", RED, "successfactors"),
    (r"(?:^|\.)icims\.com$", RED, "icims"),
    (r"(?:^|\.)avature\.net$", RED, "avature"),
    (r"(?:^|\.)oraclecloud\.com$", RED, "oracle"),
    (r"(?:^|\.)eightfold\.ai$", RED, "eightfold"),
    (r"(?:^|\.)(?:ultipro\.com|ukg\.net)$", RED, "ukg"),
    (r"(?:^|\.)taleo\.net$", RED, "taleo"),
    (r"(?:^|\.)phenompeople\.com$", AMBER, "phenom"),
    (r"(?:^|\.)linkedin\.com$", AMBER, LINKEDIN),
    (r"(?:^|\.)ashbyhq\.com$", GREEN, "ashby"),
    (r"(?:^|\.)greenhouse\.io$", GREEN, "greenhouse"),
    (r"(?:^|\.)lever\.co$", GREEN, "lever"),
    (r"(?:^|\.)workable\.com$", GREEN, "workable"),
    (r"(?:^|\.)teamtailor\.com$", GREEN, "teamtailor"),
    (r"(?:^|\.)recruitee\.com$", GREEN, "recruitee"),
    (r"(?:^|\.)smartrecruiters\.com$", GREEN, "smartrecruiters"),
    (r"(?:^|\.)personio\.(?:de|com)$", GREEN, "personio"),
]
QUERY_RULES = [("gh_jid", GREEN, "greenhouse"), ("ashby_jid", GREEN, "ashby")]
MARKERS = [  # (where, regex, tier, ats). Phenom first: its pages often link the Workday behind them.
    # "host" and "url" look only at URLs in the page (src, href, scripts), so a job text that names
    # SuccessFactors or iCIMS as a skill does not count. "code" looks at the whole page.
    ("host", r"(?:^|\.)phenompeople\.com$", AMBER, "phenom"),
    ("code", r"phapp\.ddo", AMBER, "phenom"),
    ("host", r"(?:^|\.)(?:successfactors\.(?:com|eu)|jobs2web\.com|sapsf\.[a-z.]+)$", RED, "successfactors"),
    ("host", r"(?:^|\.)(?:myworkdayjobs\.com|myworkdaysite\.com)$", RED, "workday"),
    ("host", r"(?:^|\.)icims\.com$", RED, "icims"),
    ("host", r"(?:^|\.)avature\.net$", RED, "avature"),
    ("url", r"/hcmui/candidateexperience/", RED, "oracle"),
    ("host", r"(?:^|\.)eightfold\.ai$", RED, "eightfold"),
    ("host", r"(?:^|\.)ultipro\.com$", RED, "ukg"),
    ("host", r"(?:^|\.)taleo\.net$", RED, "taleo"),
    ("url", r"greenhouse\.io/embed/", GREEN, "greenhouse"),
    ("host", r"^(?:job-)?boards(?:\.eu)?\.greenhouse\.io$", GREEN, "greenhouse"),
    ("host", r"^jobs\.ashbyhq\.com$", GREEN, "ashby"),
    ("host", r"^jobs(?:\.eu)?\.lever\.co$", GREEN, "lever"),
    ("host", r"^apply\.workable\.com$", GREEN, "workable"),
    ("host", r"(?:^|\.)teamtailor(?:-cdn)?\.com$", GREEN, "teamtailor"),
    ("host", r"\.recruitee\.com$", GREEN, "recruitee"),
    ("host", r"(?:^|\.)smartrecruiters\.com$", GREEN, "smartrecruiters"),
    ("host", r"(?:^|\.)(?:jobs|cdn)\.personio\.(?:de|com)$", GREEN, "personio"),
]
URL_IN_PAGE = re.compile(r"(?:https?:)?//([a-z0-9-]+(?:\.[a-z0-9-]+)+)(/[^\s\"'<>()\\]*)?")
PATH_RULES = [  # (path regex, tier, ats, what the signal says, weak) for career sites on the company's own domain.
    # A weak rule is a shape other sites share too (Built In uses /job/<title>/<id>), so it only
    # decides when no page could be read. A page that was read and links no SuccessFactors is not one.
    (r"^/job/[^/]+/\d{6,}/?$", RED, "successfactors", "/job/<title>/<id>/ (SuccessFactors career site)", True),
    (r"/hcmUI/CandidateExperience/", RED, "oracle", "/hcmUI/CandidateExperience/ (Oracle)", False),
    (r"/wday/cxs/", RED, "workday", "/wday/cxs/ (Workday)", False),
    (r"^/[a-z]{2}_[A-Z]{2}/[^/]+/(?:JobDetail|ApplicationMethods)", RED, "avature", "/xx_XX/careers/JobDetail (Avature)", False),
    (r"^/jobs/\d+/[^/]+/job/?$", RED, "icims", "/jobs/<id>/<title>/job (iCIMS)", False),
    (r"/careersection/", RED, "taleo", "/careersection/ (Taleo)", False),
    (r"/JobBoard/[0-9a-fA-F-]{36}/", RED, "ukg", "/JobBoard/<uuid>/ (UKG)", False),
    (r"^/careers/job/\d{9,}", RED, "eightfold", "/careers/job/<id> (Eightfold)", False),
    (r"^/[a-z]{2,8}/[a-z]{2}(?:[-_][a-z]{2})?/job/", AMBER, "phenom", "/<site>/<lang>/job/ (Phenom)", True),
]

def _marker(where, rx, low, found):
    """The host, URL part or code that matches one marker, or an empty string."""
    if where == "code":
        m = re.search(rx, low)
        return m.group(0) if m else ""
    for host, path in found:
        m = re.search(rx, host if where == "host" else host + path)
        if m:
            return host if where == "host" else m.group(0)
    return ""

def classify(url, body=""):
    """(tier, ats, signal) from the final URL, and from the page text when there is one."""
    u = split(url)
    host = (u.hostname or "").lower()
    for rx, tier, ats in HOST_RULES:
        m = re.search(rx, host)
        if m:
            return tier, ats, f"host {m.group(0).lstrip('.')}"
    q = urllib.parse.parse_qs(u.query)
    for key, tier, ats in QUERY_RULES:
        if key in q:
            return tier, ats, f"query {key}"
    low = (body or "").lower().replace("\\u002f", "/").replace("\\/", "/")  # URLs escaped inside JSON
    found = list(dict.fromkeys(URL_IN_PAGE.findall(low))) if low else []
    for where, rx, tier, ats in MARKERS:
        mark = _marker(where, rx, low, found)
        if mark:
            return tier, ats, f"page marker {mark}"
    for rx, tier, ats, what, weak in PATH_RULES:
        if (not weak or not low) and re.search(rx, u.path or ""):
            return tier, ats, f"path {what}"
    return AMBER, "unknown", "no known ATS signal"

def linkedin_apply(frag):
    if "apply-link-onsite" in frag:
        return "guest page shows Easy Apply"
    if "apply-link-offsite" in frag:
        return "guest page shows apply on company site"
    return "guest page not readable"

def tier_one(url):
    """Resolve redirects (HEAD, then GET when HEAD fails) and classify. Returns (tier, ats, host, url, signal)."""
    url = norm_url(url)
    bad = bad_url(url)
    if bad:
        return AMBER, "unknown", "?", url, bad
    with budget():
        return _tier(url)

def _tier(url):
    r = http_fetch(url, method="HEAD")
    body = ""
    if r.status >= 400 or (r.status == 0 and r.error != TIMED_OUT):  # a silent host gets no second wait
        r = http_fetch(url, accept=HTML_ACCEPT, limit=PEEK)
        body = r.text
    final = r.url or url
    tier, ats, sig = classify(final, body)
    if not body and not sig.startswith(("host", "query")) and r.status:
        g = http_fetch(final, accept=HTML_ACCEPT, limit=PEEK)  # a cheap look for Phenom and other page markers
        if g.status == 200 and g.text:
            final = g.url or final
            tier, ats, sig = classify(final, g.text)
    if r.status == 0:
        sig += f", not reached ({r.error})"
    elif r.status >= 400:
        sig += f", HTTP {r.status}"
    if ats == LINKEDIN:
        jid = linkedin_id(final) or linkedin_id(url)
        if jid:
            g = http_fetch(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{jid}", accept=HTML_ACCEPT)
            sig += ", " + linkedin_apply(g.text if g.status == 200 else "")
    host = (split(final).hostname or "").lower() or "?"
    return tier, ats, host, url, sig

def read_urls(stream):
    out = []
    for line in stream:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.search(r"https?://\S+", line)
        out.append(m.group(0) if m else line.split()[0])
    return out

def tier_row(url):
    try:
        return tier_one(url)
    except Exception as e:  # one bad URL must not cost the other rows
        return AMBER, "unknown", "?", url, f"error ({type(e).__name__}: {str(e)[:60]})"

def cmd_tier(urls):
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(tier_row, urls))
    for row in rows:
        print(" | ".join(row))
    print("hosts: " + (", ".join(dict.fromkeys(row[2] for row in rows if row[2] != "?")) or "none"))
    return 0

# ---------------------------------------------------------------------------

def usage(msg):
    print(f"error: {msg}", file=sys.stderr)
    print(__doc__.strip(), file=sys.stderr)
    return 2

def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        return usage("no command given")
    cmd, args = argv[0], argv[1:]
    if cmd in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    if cmd == "board":
        if not 1 <= len(args) <= 2 or (len(args) == 2 and args[1] != "all"):
            return usage("board takes a slug file and an optional all")
        if not os.path.isfile(args[0]):
            return usage(f"slug file not found: {args[0]}")
        return cmd_board(args[0], len(args) == 2 or not control("find.board_location_filter", bool))
    if cmd == "fetch":
        if len(args) != 1:
            return usage("fetch takes exactly one url")
        return cmd_fetch(args[0])
    if cmd == "tier":
        if not args:
            return usage("tier takes urls, or - to read them from stdin")
        urls = read_urls(sys.stdin) if args == ["-"] else args
        if not urls:
            return usage("no urls on stdin")
        return cmd_tier(urls)
    if os.path.isfile(cmd):  # the old form: ats.py <slug_file> [all]
        return cmd_board(cmd, (len(args) > 0 and args[0] == "all") or not control("find.board_location_filter", bool))
    return usage(f"unknown command: {cmd}")

if __name__ == "__main__":
    sys.exit(main())
