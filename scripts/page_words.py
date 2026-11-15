#!/usr/bin/env python3
"""The words of the new control page: reword() puts a sentence the model wrote into the new words.

A library. The word list is config/page_words.toml. The model still writes the engine's old words, and reword()
turns them into the new ones. No file is read when this is imported: the list is read at the first call and kept.

    reword(text, keep=(), today=None)   a sentence in the new words
    plain(text, keep=(), today=None)    free text about a role: the same steps less step 4, the word pairs
    pairs()                             the pairs of old and new, in the order reword tries them
    table(name)                         one table of the file: words, files, values, outcomes, cancelled, flags, regions or
                                        controls, or never_say, the list of the words a friend's page never says
    cancel_line(key, day)               a line of [cancelled] with the day in it, or with no day where none is on record
    file_name(path)                     the plain name of a file, or ''
    region(place), regions()            the region of a place, and the regions in the order the page lists them
    clear()                             forget the file, so the next call reads it again (for a test)

What reword does, in this order. The page's own P.reword follows the same steps on a line from the database.

  1. What is not text, or is empty, comes back as it came.
  2. Text inside double quotes, straight or curly, is a person's own and is never changed. A quote may run over
     lines but not over a blank line, and holds at most 600 characters.
  3. Each name in keep (a company, a role or a place from the tracker, or a file name of a record) is never
     changed. The longest is set aside first, so Room Co stays whole where Room is kept too.
  4. The pairs of [words]: whole words only, as written, capitals too. The longest old word that fits wins. No new
     word holds an old word, so a new word alone is never swapped again. An old word with a capital that opens a
     sentence gives its new word a capital, so Radar rows wait. reads Found roles wait.
  5. One date form: 2026-11-06 reads 6 Nov, another year keeps its year, and 6 nov reads 6 Nov.
  6. No dash that breaks a sentence and no semicolon: a dash between two numbers reads to, any other reads as a
     comma, and a semicolon reads as a full stop before a capital and as a comma elsewhere.
  7. A file or a path reads as its plain name from [files]. One that has none reads a file, and a bracket that
     only points at one leaves. A folder in code marks (archive/, ~/notes) reads as its plain name from [files]
     too, and one that has none reads a folder.
  8. A bare code leaves: a card (e25), a task (T5), a row (R94, Pipeline 42, Radar R12), an improvement (i07).
     To decide with a plain number after it is a count in the new words and stays.
  9. The spaces, commas and stops that a cut left behind are tidied.

Then the nine steps run again on what came out, until the text no longer changes (PASSES, four at most), so a
second call never changes a line: a new word or a cut code can set two words side by side that make an old word,
as Show it here facts reads Open facts and then Facts to fill in.

It is a port of reword() and plain() of the preview's extract.py, less three things that needed its tables or
guessed: a row number is never swapped for its company, a task code is never swapped for its name, and a bare 04
outside code marks is left as the number it is.
"""
import datetime as dt
import re
import tomllib
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "config" / "page_words.toml"
TABLES = ("words", "files", "values", "outcomes", "cancelled", "flags", "regions", "controls", "never_say")
CANCEL_KEYS = ("line", "short", "mark")  # the lines of [cancelled], each with {day} once
REGION_TABLES = ("places", "wide", "last")  # read in this order: a city or a country, a wide word, then the rest
OTHER = "Other"  # the region of a place no line fits, when the file names none
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
EXT = r"(?:md|py|toml|json|js|mjs|html|tex|xlsx|txt|pdf)"
# A quote may run over lines, but never over a blank line, so a stray mark never holds the next paragraph.
QUOTE = re.compile(r'("(?:[^"\n]|\n(?![ \t]*\n)){0,600}"|\u201c(?:[^\u201d\n]|\n(?![ \t]*\n)){0,600}\u201d)')
PASSES = 4  # reword runs its steps again until the text no longer changes, at most this many times
HELD, HELD_END = "\ue000", "\ue001"  # a name set aside reads HELD, its number, HELD_END while the steps run
NO_NAME = "\u0003"  # a file with no plain name, until the tidy step
# A folder in code marks: one that ends with a slash (archive/, config/boards/) or one under the home folder (~/notes).
FOLDER = re.compile(r"(?:~/|/)?(?:[\w.\-]+/)+|~/[\w.\-]+(?:/[\w.\-]+)*/?")
NO_FOLDER = "a folder"  # what a folder with no plain name reads

_KEPT = {}  # what the file holds, by its path, with what was worked out from it


def clear():
    """Forget what was read, so the next call reads the file again."""
    _KEPT.clear()


def _stop(line):
    raise SystemExit(f"config/page_words.toml: {line}")


def _load():
    key = str(FILE)
    if key in _KEPT:
        return _KEPT[key]
    try:
        with open(FILE, "rb") as f:
            raw = tomllib.load(f)
    except FileNotFoundError:
        _stop("the file is missing. It holds the words of the new page, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        _stop(f"it does not read as TOML ({e}).")
    for name in raw:
        if name not in TABLES:
            _stop(f"the table [{name}] is not one of {', '.join(TABLES)}.")
    for name in ("words", "files", "values", "outcomes", "cancelled", "flags", "controls"):
        t = raw.setdefault(name, {})
        for k, v in (t.items() if isinstance(t, dict) else [(name, t)]):
            if not isinstance(t, dict) or not isinstance(v, str) or not k.strip() or not v.strip():
                _stop(f"[{name}] holds '{k}', which is not a pair of two texts.")
    never = raw.setdefault("never_say", [])
    if not isinstance(never, list) or not all(isinstance(w, str) and w.strip() for w in never):
        _stop("never_say is not a list of words.")
    for k, v in raw["cancelled"].items():
        if k not in CANCEL_KEYS or v.count("{day}") != 1:
            _stop(f"[cancelled] holds '{k}', which is not one of {', '.join(CANCEL_KEYS)} with {{day}} in it once.")
    regions = raw.setdefault("regions", {})
    for name in REGION_TABLES:
        t = regions.setdefault(name, {})
        for k, v in (t.items() if isinstance(t, dict) else [(name, t)]):
            if not isinstance(t, dict) or not isinstance(v, list) or not all(isinstance(w, str) and w.strip() for w in v):
                _stop(f"[regions.{name}] holds '{k}', which is not a list of words.")
    for k in regions:
        if k not in REGION_TABLES + ("order", "other"):
            _stop(f"[regions] holds '{k}', which is not one of order, other, {', '.join(REGION_TABLES)}.")
    kept = {"raw": raw}
    old = sorted(raw["words"], key=lambda w: (-len(w), w))
    kept["pairs"] = [(w, raw["words"][w]) for w in old]
    kept["swap"] = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in old) + r")(?!\w)") if old else None
    kept["places"] = [[(name, re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(_fold(w)) for w in words) + r")(?![a-z0-9])"))
                       for name, words in regions[tier].items() if words] for tier in REGION_TABLES]
    _KEPT[key] = kept
    return kept


def table(name):
    """One table of config/page_words.toml as it is written: words, files, values, outcomes, cancelled, flags, regions or
    controls, or the list never_say."""
    if name not in TABLES:
        raise KeyError(name)
    return _load()["raw"][name]


def cancel_line(key, day):
    """A line of [cancelled] (line, short or mark) with the day he said so in place of {day}. With no day on record the
    day leaves with the word on before it, as the page's own copy does (P.store, store.js cancelLine)."""
    t = table("cancelled").get(key)
    if not t:
        _stop(f"[cancelled] has no '{key}'. Restore the file from git.")
    return t.replace("{day}", day) if day else re.sub(r"\s*(?:on )?\{day\}", "", t)


def pairs():
    """[(old, new)] of [words], the longest old word first, which is the order reword tries them in."""
    return list(_load()["pairs"])


# ---------- the regions ----------

def _fold(text):
    """Lower case with no accent, so krakow fits the city as the Poles write it."""
    s = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("\u0142", "l").replace("\u00f8", "o")


def region(place):
    """The region of a place: that of the first city or country it names, else of the first wide word, else of the
    last table, else Other. Each word is read as a whole word."""
    kept = _load()
    p = _fold(place)
    for tier in kept["places"]:
        best = None
        for name, pat in tier:
            m = pat.search(p)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), name)
        if best:
            return best[1]
    return str(kept["raw"]["regions"].get("other") or OTHER)


def regions():
    """Every region in the order the page lists them: the order of the file, then any it leaves out, Other last."""
    raw = _load()["raw"]["regions"]
    other = str(raw.get("other") or OTHER)
    named = [n for tier in REGION_TABLES for n in raw[tier]]
    out = []
    for n in list(raw.get("order") or []) + named:
        if n != other and n not in out:
            out.append(n)
    return out + [other]


# ---------- a sentence in the new words ----------

def file_name(path):
    """The plain name of a file from [files], by its path or by its name alone, or ''."""
    files = _load()["raw"]["files"]
    path = str(path or "").strip().strip("`")
    if path in files:
        return files[path]
    if path.endswith("/") and path.rstrip("/") in files:  # a folder by its name with or without its last slash
        return files[path.rstrip("/")]
    if path.startswith("memory/") or "/memory/" in path:
        return "Claude's private notes"
    return files.get(path.rsplit("/", 1)[-1], "")


def _day(iso, year):
    """2026-11-06 reads 6 Nov. Another year keeps its year. A day that is no day stays as written."""
    try:
        d = dt.date(int(iso[:4]), int(iso[5:7]), int(iso[8:10]))
    except ValueError:
        return None
    return f"{d.day} {MON[d.month - 1]}" if d.year == year else f"{d.day} {MON[d.month - 1]} {d.year}"


def _tick(m):
    inner = m.group(1)
    if re.fullmatch(r"0[1-9]", inner):
        return file_name(inner) or inner
    f = re.match(rf"((?:[\w.~\-]+/)*[\w.\-]+\.{EXT})(?:\s.*)?$", inner)
    if f or inner.startswith("memory/"):
        return file_name(f.group(1) if f else inner) or NO_NAME
    if FOLDER.fullmatch(inner):
        return file_name(inner) or NO_FOLDER
    return inner


def _path(m):
    return file_name(m.group(0)) or NO_NAME


def _bare(m):
    """A file named with no folder. A name such as Node.js, with a capital and no plain name, is a product and stays."""
    name = m.group(0)
    if name.endswith(".js") and name[:1].isupper() and not file_name(name):
        return name
    return file_name(name) or NO_NAME


def _plain(p, year):
    """Steps 5 to 8 on one stretch of text that holds no quote and no kept name."""
    day = lambda iso, m: _day(iso, year) or m.group(0)
    # 5. dates
    p = re.sub(r"\b(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}[:\d.]*Z?", lambda m: day(m.group(1), m), p)
    p = re.sub(r"\b(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})(?::\d{2})?",
               lambda m: f"{_day(m.group(1), year)} {m.group(2)}" if _day(m.group(1), year) else m.group(0), p)
    p = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", lambda m: day(m.group(0), m), p)
    p = re.sub(r"\b((?:19|20)\d{2})-(0[1-9]|1[0-2])\b(?![-\d])", lambda m: f"{MON[int(m.group(2)) - 1]} {m.group(1)}", p)
    p = re.sub(r"\b(\d{1,2}) (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b",
               lambda m: f"{m.group(1)} {m.group(2).capitalize()}", p)
    # 6. dashes and semicolons
    p = re.sub(r"(?<=\d)\s*[\u2014\u2013]\s*(?=\d)", " to ", p)
    p = re.sub(r"\s*[\u2014\u2013]\s*", ", ", p)
    p = re.sub(r"\s+--\s+", ", ", p).replace("--", ", ")
    p = re.sub(r";\s+(?=[A-Z])", ". ", p)
    p = re.sub(r"\s*;\s*", ", ", p)
    # 7. files and paths
    p = re.sub(r"`([^`\n]+)`", _tick, p)
    p = re.sub(rf"(?<![\w/@.])~?/?(?:[\w.~\-]+/)+[\w.\-]+\.{EXT}\b", _path, p)
    p = re.sub(r"\b[\w\-]+\.(?:md|py|toml|js|mjs|tex|xlsx)\b", _bare, p)
    # 8. codes
    p = re.sub(r"\s*\((?:eyes |on )?cards? e\d{2}(?: and e\d{2})?\)", "", p)
    p = re.sub(r"\(cards? e\d{2}: ", "(", p)
    p = re.sub(r",\s*cards? e\d{2}(?: and e\d{2})? asks?\b", "", p)
    p = re.sub(r",?\s*(?:on |in |answered on )cards? e\d{2}(?: and e\d{2})?", "", p)
    p = re.sub(r",\s*cards? e\d{2}(?: and e\d{2})?", "", p)
    p = re.sub(r"\b(?:eyes )?cards? e\d{2}(?: and e\d{2})?", "a decision of yours", p)
    p = re.sub(r"\be\d{2}\b", "", p)
    # A row of Pipeline is a number, a row of Radar is R and a number. Radar reads To decide by now, and To decide
    # with a plain number after it is a count in the new words, so it stays.
    p = re.sub(r"\s*\((?:(?:Pipeline|row|tracker row) R?\d+|(?:Radar|To decide) R\d+)\)", "", p)
    p = re.sub(r"\b(?:(?:Pipeline|tracker row) R?\d+|(?:Radar|To decide) R\d+)\b", "the tracker", p)
    p = re.sub(r"\s*\((?:task|tasks) T\d+(?: and T\d+)?\)", "", p)
    p = re.sub(r"\b(?:task|tasks) T\d+(?: and T\d+)?", "a task", p)
    p = re.sub(r"\bT\d{1,2}\b", "", p)
    p = re.sub(r"\s*\((?:his call )?Y\d\)", "", p)
    p = re.sub(r"\bR\d{1,3}\b", "", p)
    p = re.sub(r"\bi\d{2,3}\b", "", p)
    return p


def _tidy(out):
    """Step 9: what a cut left behind."""
    out = re.sub(r"\s*\([^()]*" + NO_NAME + r"[^()]*\)", "", out)  # a bracket that only points at a file leaves
    out = re.sub(r"\s*" + NO_NAME + r" (?:task|line|lines) \d+(?: to \d+)?", "", out)
    out = re.sub(r"\.\s*" + NO_NAME + r"\s*(?=\.|$)", "", out)
    out = out.replace(NO_NAME, "a file")
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r" +([,)])", r"\1", out)
    out = re.sub(r" +\.(?=\s|$)", ".", out)
    out = re.sub(r"(?<!\.)\.\s*\.(?!\.)", ".", out)
    out = re.sub(r"\(\s*\)", "", out)
    out = re.sub(r",(?:\s*,)+", ",", out)
    out = re.sub(r"\(\s*,\s*", "(", out)
    out = re.sub(r",\s*\.(?=\s|$)", ".", out)
    return out.strip()


def _names(keep):
    if isinstance(keep, str):
        keep = (keep,)
    names = {str(k) for k in (keep or ()) if k is not None and str(k).strip()}
    return sorted(names, key=lambda n: (-len(n), n))


def reword(text, keep=(), today=None):
    """The text in the new words, by the nine steps at the top of this file, run again until the text no longer
    changes. keep holds the names that stay as they are: a company, a role or a place from the tracker, or a file
    name of a record. today sets the year a date may leave out."""
    return _steps(text, keep, today, pairs=True)


def plain(text, keep=(), today=None):
    """His and Claude's free text about a role, as the page shows it: the steps of reword with step 4, the word
    pairs, left out, so a gap that says no room to show it stays as written (ruling 3 of the lead, 11 Nov). keep and
    today are read as reword reads them."""
    return _steps(text, keep, today, pairs=False)


def _steps(text, keep, today, pairs):
    if not isinstance(text, str) or not text:
        return text
    kept = _load() if pairs else dict(_load(), swap=None)
    names = _names(keep)
    year = (today or dt.date.today()).year
    hold = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)") if names else None
    out = text
    for _ in range(PASSES):
        again = _once(out, kept, hold, year)
        if again == out:
            break
        out = again
    return out


OPENS = re.compile(r"(?:\A\s*|[.!?]\s+|\n\s*)\Z")  # what stands before the first word of a sentence


def _swapped(m, text, new):
    """The new word of one pair. An old word with a capital that opens a sentence gives its new word a capital too,
    so Radar rows wait. reads Found roles wait."""
    old, out = m.group(0), new[m.group(0)]
    if old[:1].isupper() and out[:1].islower() and OPENS.search(text, 0, m.start()):
        out = out[0].upper() + out[1:]
    return out


def _once(text, kept, hold, year):
    """The nine steps, once."""
    held = []

    def aside(m):
        held.append(m.group(0))
        return f"{HELD}{len(held) - 1}{HELD_END}"

    swap, new = kept["swap"], kept["raw"]["words"]
    parts = QUOTE.split(text.replace(HELD, "").replace(HELD_END, "").replace(NO_NAME, ""))
    for i in range(0, len(parts), 2):
        p = parts[i]
        if hold:
            p = hold.sub(aside, p)
        if swap:
            p = swap.sub(lambda m, p=p: _swapped(m, p, new), p)
        parts[i] = _plain(p, year)
    for i in range(1, len(parts), 2):  # a quote is set aside whole, so the tidy step never reaches into it
        held.append(parts[i])
        parts[i] = f"{HELD}{len(held) - 1}{HELD_END}"
    out = _tidy("".join(parts))
    return re.sub(HELD + r"(\d+)" + HELD_END, lambda m: held[int(m.group(1))], out)
