#!/usr/bin/env python3
"""Job search controls: config/controls.toml holds every switch the job search uses.

Usage
  python3 scripts/controls.py show [part]        every switch, its value, what it does and where it acts
  python3 scripts/controls.py get <part.key>     one value, for skills and scripts (a list prints one item per line)
  python3 scripts/controls.py check              the file parses and every switch has its comment
  python3 scripts/controls.py set <part.key> <value>   change one value in place, every comment kept

Scripts import it:  from controls import get as control,  then  control("replies.no_response_days", int).
A missing file, a missing switch or a value of the wrong type stops with one line that names
the file and the switch. There is no silent default, so the file stays the only home of a value.

Each switch has a comment block right above it: what it does, then "Read by:" and the file
that acts on it. A blank line or a [section] header ends a comment block.

set changes the value on the switch's own line and nothing else. It refuses a key the file
does not have (it never adds one), a part, and a value of another type than the one there now:
true or false for an on and off switch, a whole number of 0 or more for a number, one line of
text for text, and an array such as ["a", "b"] for a list. Dates and tables change by hand.
It also refuses a pattern that does not compile (REGEX_LISTS), a number outside its limits (LIMITS),
a name off a closed list (CHOICES, and VALUES for every switch in [values]) and an empty list where one must hold something (NOT_EMPTY), since
these guard what runs. Every whole number switch has its limits, so a stray 0 cannot, for example, close
every sent role at the next sweep. check says the same of the file as it stands, so a hand edit cannot
hide a broken pattern.
A flip on the control page's Settings tab goes through the same code (control_page.py apply).
A set from the command line also counts the change in config/map_handled.json, commit it with
the switch, so a flip made on the page before it is never applied over it.

Set JOB_CONTROLS to read another copy of the file (tests do this).
"""
import ast
import datetime as dt
import json
import math
import os
import re
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import portable

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "config" / "controls.toml"
READ_BY = "Read by:"
HEADER = re.compile(r"^\[([A-Za-z0-9_.]+)\]\s*(#.*)?$")
KEY = re.compile(r"^([A-Za-z0-9_]+)\s*=")
# The lists read as regular expressions. scripts/ats.py and scripts/find.py compile them at import, so one
# broken pattern stops every posting read. replies.sender_patterns and subject_patterns are search words.
REGEX_LISTS = {"find.title_patterns", "find.title_exclude", "find.locations", "find.remote_outside", "find.remote_outside_text", "find.gambling_patterns", "find.crypto_patterns",
               "find.high_fit_patterns", "replies.cancel_patterns", "replies.invite_patterns", "replies.rejection_patterns",
               "replies.receipt_patterns"}
# Every whole number switch, (lowest, highest). The page shows and refuses by them too (map_controls.py).
LIMITS = {
    "find.posted_within_days": (0, 365),  # 0 keeps every date
    "find.cap_per_run": (1, 500),
    "find.radar_stale_days": (7, 365),
    "build.cv_pages": (1, 3),
    "submit.easy_apply_daily_cap": (1, 50),
    "submit.rows_per_session": (1, 50),
    "submit.max_failed_submits": (1, 5),
    "submit.linkedin_fetch_pause_ms": (100, 10000),
    "replies.window_days": (1, 90),
    "replies.follow_up_days": (1, 60),
    "replies.no_response_days": (14, 120),  # 0 would move every sent role to Archive at the next sweep
    "actions.daily_cap": (1, 100),
    "actions.stale_hours": (1, 336),  # 336 hours are the 14 days a session reads presses over (run_action.BACK_DAYS)
}
# A list whose items come from a closed set. find.channels holds the keys of find.CHANNELS, kept here since
# find.py imports this module (a test holds the two equal). An unknown name would stop every morning's find.
CHOICES = {"find.channels": ("boards", "linkedin_saved", "lennys"),
           # the two times a starter kit's setup offers the press timer, each read in full by every reader of the time
           # (run_job.every_problem), so the page offers them and nothing else (D1 of T27 session 5)
           "schedule.pickup.every": ("every 3 hours from 08:00 to 22:00", "every 12 hours from 08:00 to 20:00")}
# What a values switch does with a role in its sector, as 04-job-evaluation.md (Gates) reads it. Every switch in
# [values] takes one of these, so a word the judge cannot read never lands there.
VALUES = ("ask", "flag", "build", "skip")
# The lists that keep at least one pattern. The gambling words are how the find marks a role for his Gambling switch,
# whatever it is set to, so they are never all dropped. With no cancel pattern a cancel reads as a rejection, which
# closes a role at Sent and is never logged as the cancel it is (T27, C3), so one stays there too
NOT_EMPTY = {"find.gambling_patterns", "replies.cancel_patterns"}


class ControlsError(SystemExit):
    """A broken or incomplete controls file. Exits with its message when not caught."""


def path():
    return Path(os.environ.get("JOB_CONTROLS") or DEFAULT).expanduser().resolve()


def rel(p):
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


@lru_cache(maxsize=None)
def _load(p):
    try:
        with open(p, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise ControlsError(f"{rel(p)} not found. It holds every switch, restore it from git.")
    except tomllib.TOMLDecodeError as e:
        raise ControlsError(f"{rel(p)} does not parse: {e}")


def load():
    return _load(path())


def get(key, kind=None):
    """The value at a dotted key such as "submit.easy_apply_daily_cap". kind, when given,
    is checked (bool is not accepted where int is asked)."""
    node = load()
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ControlsError(f"{rel(path())} has no switch {key}")
        node = node[part]
    if kind is not None and (not isinstance(node, kind) or (kind is int and isinstance(node, bool))):
        names = kind.__name__ if isinstance(kind, type) else " or ".join(k.__name__ for k in kind)
        raise ControlsError(f"{rel(path())}: {key} is {fmt(node)}, it must be a {names}")
    return node


def notes():
    """{dotted key: (what it does, where it acts)} from the comment block above each switch."""
    out, table, block = {}, "", []
    for line in path().read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            block = []
        elif s.startswith("#"):
            block.append(s.lstrip("#").strip())
        elif m := HEADER.match(s):
            table, block = m.group(1), []
        elif m := KEY.match(s):
            text = " ".join(block)
            what, _, where = text.partition(READ_BY)
            out[f"{table}.{m.group(1)}" if table else m.group(1)] = (what.strip(), where.strip())
            block = []
        else:
            block = []
    return out


def part_notes():
    """{section: intro} from the comment block right under each [section] header that a
    blank line ends. A block that runs into a switch belongs to the switch instead."""
    out, table, block, open_ = {}, None, [], False
    for line in path().read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if m := HEADER.match(s):
            table, block, open_ = m.group(1), [], True
        elif open_ and s.startswith("#"):
            block.append(s.lstrip("#").strip())
        else:
            if open_ and not s and block:
                out[table] = " ".join(block)
            open_ = False
    if open_ and block:
        out[table] = " ".join(block)
    return out


def switches(node=None, prefix=""):
    """Every leaf value as (dotted key, value), in file order."""
    node = load() if node is None else node
    for k, v in node.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            yield from switches(v, key)
        else:
            yield key, v


def fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    return str(v)


def plain(v):
    """A value as a skill or shell reads it: strings unquoted, lists one item per line."""
    if isinstance(v, list):
        return "\n".join(plain(x) for x in v)
    if isinstance(v, dict):
        return "\n".join(f"{k} = {fmt(x)}" for k, x in switches(v))
    return v if isinstance(v, str) else fmt(v)


# The mark a starter kit writes on a text switch, or on a line of a profile, that holds no value yet: TBD, as in TBD - ask.
# An address that only opens on the three letters, such as tbd.jobs@example.com, is a value.
TBD = re.compile(r"\s*TBD(?:\s*-\s*ask\b)?(?![\w@]|\.\w)", re.I)


def unset(v):
    """Whether a text switch holds no value yet: empty, or still opening on TBD. scripts/replies.py reads such a mailbox as
    no Gmail search, map_work.py as the mail read waiting, and map_controls.py marks its row for the page. A switch that is
    not text is always set."""
    return isinstance(v, str) and (not v.strip() or bool(TBD.match(v)))


def kind_of(v):
    """The name the Settings tab and set use for a value's type."""
    if isinstance(v, bool):
        return "bool"
    for t, name in ((int, "int"), (float, "float"), (str, "str"), (list, "list")):
        if isinstance(v, t):
            return name
    return "other"


def toml_string(s):
    """A TOML basic string. Quotes, backslashes, control characters and the Unicode line
    separators are escaped, so the value stays on its one line."""
    out = []
    for c in s:
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\t":
            out.append(c)
        elif ord(c) < 0x20 or ord(c) in (0x7F, 0x85, 0x2028, 0x2029):
            out.append(f"\\u{ord(c):04X}")
        else:
            out.append(c)
    return '"' + "".join(out) + '"'


def literal(v):
    """A value as TOML writes it."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return toml_string(v)
    if isinstance(v, list):
        return "[" + ", ".join(literal(x) for x in v) + "]"
    raise ControlsError(f"a {type(v).__name__} value is changed by hand in {rel(path())}")


def choices(key):
    """The closed set a switch takes: a list's items or a text's one value. None when it takes any value."""
    return CHOICES.get(key) or (VALUES if key.startswith("values.") else None)


def bad_value(key, v):
    """What is wrong with a value this key's rules refuse, or an empty text. Each pattern of a regex list
    must compile, a number must sit inside its limits, a list that guards a press keeps one item, and a
    list of names holds only names its closed set knows."""
    if key in LIMITS and not LIMITS[key][0] <= v <= LIMITS[key][1]:
        return f"{key} is a number from {LIMITS[key][0]} to {LIMITS[key][1]}, not {v}"
    if key in NOT_EMPTY and not v:
        return f"{key} must keep at least one pattern"
    allowed = choices(key)
    off = [str(x) for x in (v if isinstance(v, list) else [v]) if x not in allowed] if allowed else []
    if off:
        return f"{key} holds only {', '.join(allowed)}, not {off[0]}"
    for item in v if key in REGEX_LISTS else []:
        try:
            re.compile(str(item))
        except re.error as e:
            return f"{key}: the pattern {item!r} does not read, {e}"
    return ""


# The line bad_value refuses a pattern with, and the openings of the lines _parsed refuses a value of another kind
# with, so refused_for reads them back.
PATTERN_LINE = re.compile(r"""(?P<key>[A-Za-z0-9_.]+): the pattern (?P<item>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*") does not read, """)
KIND_LINES = ("is an on and off switch,", "is a whole number of 0 or more,", "is a number of 0 or more,",
              "is one line of text,", "is a list,", "is a list of ")


def refused_for(key, line):
    """What a line of parse refused a value of key for, read back from the line, so the page's words
    (map_controls.refusal_words) and a move into a newer kit (kit_update.py) can say it plainly: ("limits", (lowest,
    highest)), ("choices", the closed set), ("keep", None) for a list that keeps one item, ("pattern", the item that
    does not compile), ("kind", None) for a value of another kind, or ("", None) for any other line."""
    if line.startswith(f"{key} is a number from ") and key in LIMITS:
        return "limits", LIMITS[key]
    if line.startswith(f"{key} holds only ") and choices(key):
        return "choices", choices(key)
    if line == f"{key} must keep at least one pattern":
        return "keep", None
    m = PATTERN_LINE.match(line)
    if m and m["key"] == key:
        return "pattern", ast.literal_eval(m["item"])
    if any(line.startswith(f"{key} {w}") for w in KIND_LINES):
        return "kind", None
    return "", None


def parse(key, old, text):
    """text as a value of old's type, or ControlsError naming what it must be."""
    v = _parsed(key, old, text)
    why = bad_value(key, v)
    if why:
        raise ControlsError(why)
    return v


def _parsed(key, old, text):
    want = kind_of(old)
    t = text.strip()
    if want == "bool":
        if t not in ("true", "false"):
            raise ControlsError(f"{key} is an on and off switch, its value is true or false, not {text!r}")
        return t == "true"
    if want == "int":
        if not re.fullmatch(r"[0-9]{1,18}", t):
            raise ControlsError(f"{key} is a whole number of 0 or more, not {text!r}")
        return int(t)
    if want == "float":
        try:
            v = float(t)
        except ValueError:
            v = math.nan
        if not math.isfinite(v) or v < 0:
            raise ControlsError(f"{key} is a number of 0 or more, not {text!r}")
        return v
    if want == "str":
        if "\n" in text or "\r" in text:
            raise ControlsError(f"{key} is one line of text, the value has a line break")
        return text
    if want == "list":
        try:
            v = tomllib.loads(f"v = {t}")["v"]
        except tomllib.TOMLDecodeError:
            v = None
        if not isinstance(v, list):
            raise ControlsError(f'{key} is a list, write it as an array such as ["a", "b"], not {text!r}')
        kinds = {kind_of(x) for x in v}
        have = {kind_of(x) for x in old}
        if len(kinds) > 1 or (have and kinds and kinds != have) or kinds - {"str", "int", "float", "bool"}:
            names = " or ".join(sorted(have)) or "one kind of"
            raise ControlsError(f"{key} is a list of {names} values, the new list has {', '.join(sorted(kinds))}")
        return v
    raise ControlsError(f"{key} holds a {type(old).__name__}, which is changed by hand in {rel(path())}")


def same(a, b):
    return kind_of(a) == kind_of(b) and a == b and (
        not isinstance(a, list) or all(same(x, y) for x, y in zip(a, b)))


def _value_end(rest, old):
    """Where the value ends in the text after "=" on its line, so a trailing comment
    can stay. None when the value does not end on this line."""
    for i in [i for i, c in enumerate(rest) if c == "#"] + [len(rest)]:
        try:
            if same(tomllib.loads("v =" + rest[:i])["v"], old):
                return i
        except tomllib.TOMLDecodeError:
            pass
    return None


def set_value(key, text):
    """Change one switch in place. Returns (old, new). Every other line of the file stays
    as it was, comments included, and the file is checked again before it is replaced."""
    p = path()
    old = get(key)
    if isinstance(old, dict):
        raise ControlsError(f"{key} is a part, name one switch in it, for example {next(iter(switches(old, key)), ('x',))[0]}")
    new = parse(key, old, text)
    if same(old, new):
        return old, new
    table, _, name = key.rpartition(".")
    raw = p.read_text(encoding="utf-8")
    lines = [x for x in re.split(r"(?<=\n)", raw) if x]  # TOML ends a line at \n only
    current, at = "", None
    for i, line in enumerate(lines):
        s = line.strip()
        if m := HEADER.match(s):
            current = m.group(1)
        elif current == table and (m := KEY.match(s)) and m.group(1) == name:
            at = i
            break
    if at is None:
        raise ControlsError(f"{rel(p)}: the line of {key} was not found, change it by hand")
    line = lines[at]
    body = line.rstrip("\r\n")
    ending = line[len(body):]
    eq = body.index("=")
    end = _value_end(body[eq + 1:], old)
    if end is None:
        raise ControlsError(f"{rel(p)}: {key} spans more than one line, change it by hand")
    rest = body[eq + 1:]
    tail = rest[end:]
    gap = rest[:end][len(rest[:end].rstrip()):] if tail else ""
    lines[at] = body[:eq + 1] + " " + literal(new) + gap + tail + ending
    text_new = "".join(lines)
    try:
        after = tomllib.loads(text_new)
    except tomllib.TOMLDecodeError as e:
        raise ControlsError(f"{rel(p)}: the change to {key} would not parse ({e}), nothing written")
    before = dict(switches(tomllib.loads(raw)))
    now = dict(switches(after))
    before[key] = new
    comments = lambda t: [x for x in t.split("\n") if x.strip().startswith("#")]
    if list(before) != list(now) or any(not same(before[k], now[k]) for k in before) \
            or comments(raw) != comments(text_new):
        raise ControlsError(f"{rel(p)}: the change to {key} touched more than its value, nothing written")
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text_new, encoding="utf-8")
    os.replace(tmp, p)
    _load.cache_clear()
    return old, new


def cmd_show(args):
    if len(args) > 1:
        return usage("show takes at most one part")
    want = args[0] if args else None
    if want is not None:
        get(want)  # stops with one line when the part or switch is missing
    info = notes()
    print(f"# {rel(path())}")
    for part, node in load().items():
        if want and part != want.split(".")[0]:
            continue
        print(f"\n[{part}]")
        found = switches(node, part) if isinstance(node, dict) else [(part, node)]
        leaves = [(k, v) for k, v in found if not want or k == want or k.startswith(want + ".")]
        if not leaves:
            print("  no switches yet")
        for key, v in leaves:
            what, where = info.get(key, ("", ""))
            print(f"  {key} = {fmt(v)}")
            if what:
                print(f"      {what}")
            print(f"      read by: {where or 'NOT SAID, add a Read by: comment'}")
    return 0


def cmd_get(args):
    if len(args) != 1:
        return usage("get takes one dotted key, for example submit.easy_apply_daily_cap")
    print(plain(get(args[0])))
    return 0


def cmd_check(args):
    if args:
        return usage("check takes no arguments")
    info = notes()
    missing = [k for k, _ in switches() if not info.get(k, ("", ""))[1]]
    for k in missing:
        print(f"{k}: no comment with '{READ_BY}' above it")
    broken = [why for k, v in switches() if (why := bad_value(k, v))]
    for why in broken:
        print(why)
    n = sum(1 for _ in switches())
    print(f"{rel(path())}: {n} switches, {len(missing)} without a home, {len(broken)} with a value that cannot run")
    return 1 if missing or broken else 0


def handled_path():
    """config/map_handled.json, next to the switches file. "switches" counts the changes of each
    switch made through set (gen, and map_at and value of the last one), "requests" lists the page's
    switch flips sessions handled. map_controls.py builds the Settings tab from it and apply checks it."""
    return path().parent / "map_handled.json"


@contextmanager
def record_lock():
    """Wait for and hold the lock on config/map_handled.json, so a set in a session and an apply of
    the page's flips never change a switch or the record at the same time."""
    with open(handled_path().with_name("map_handled.lock"), "a", encoding="utf-8") as f:
        portable.lock(f)
        try:
            yield
        finally:
            portable.unlock(f)


def load_handled():
    p = handled_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as e:
        raise ControlsError(f"{rel(p)} is not JSON ({e}), restore it from git")
    if not isinstance(d, dict):
        raise ControlsError(f"{rel(p)} must hold one object, restore it from git")
    return d


def save_handled(d):
    p = handled_path()
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=p.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, p)


def text_of(v):
    """A value in the text form set reads."""
    return v if isinstance(v, str) else literal(v)


def gen_of(record, key):
    """How many changes the record counts for this switch."""
    n = (record.get("switches") or {}).get(key, {}).get("gen", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def count_change(record, key, new, map_at=None):
    """Count one change of key to new. map_at is the time of the page's flip that made it."""
    record.setdefault("switches", {})[key] = {"gen": gen_of(record, key) + 1, "map_at": map_at, "value": text_of(new)}


def cmd_set(args):
    if len(args) != 2:
        return usage("set takes one dotted key and one value, for example set submit.rows_per_session 10")
    with record_lock():
        d = load_handled()  # a broken record stops before anything changes
        old, new = set_value(*args)
        if not same(old, new):
            count_change(d, args[0], new)
            save_handled(d)
    if same(old, new):
        print(f"{args[0]}: already {fmt(old)}, nothing changed")
    else:
        print(f"{args[0]}: was {fmt(old)}, now {fmt(new)}")
        print("Commit config/controls.toml config/map_handled.json, then rebuild and publish the control page "
              "(python3 scripts/control_page.py build, its docstring says how), so a flip there counts from this change.")
    return 0


def usage(msg):
    print(f"controls.py: {msg}\n\n{__doc__.strip()}", file=sys.stderr)
    return 2


COMMANDS = {"show": cmd_show, "get": cmd_get, "check": cmd_check, "set": cmd_set}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] not in COMMANDS:
        if argv and argv[0] in ("-h", "--help", "help"):
            print(__doc__.strip())
            return 0
        return usage("unknown command" if argv else "no command given")
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
