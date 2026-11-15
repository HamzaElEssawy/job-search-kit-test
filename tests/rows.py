#!/usr/bin/env python3
"""The rows a test needs, in its own temp copy of the tracker, from any tracker.

No test picks a row of the live tracker by its stage or its place. A test copies the workbook source() names into
its temp folder with copy_to(), then asks here for the rows it needs. Each helper hands back the copy's own rows
first, in sheet order, so on the live tracker a test reads the rows it always read, odd cells and all. What the copy
lacks is made on the copy only, through the commands of scripts/tracker.py run in this process with the tracker
pointed at the copy: add, archive, radar-add, radar-decide, radar-verdict, promote and protocol-set. No cell is
written around them. So a test passes alike on the live tracker, on a copy aged past the 30 day sweep and on the
kit's empty tracker. In the repo the starter kit is made from, a rule in tests/test_repo_rules.py fails a pick by
stage or by place anywhere else in tests/. The kit does not ship that rule.

TEST_TRACKER_FROM, when set, is the path of the workbook every test copies instead of job_search_tracker.xlsx.

No test pins the live switches either. A flip on the Settings tab writes config/controls.toml, so a test that needs
a switch at a value copies the file with controls_to() and writes that value on its copy, through the code
controls.py set runs. A test that reads the live file itself, as tests/test_controls.py does, reads only what a flip
never changes: it passes controls.py check, and each part, switch and home is there.
TEST_CONTROLS_FROM, when set, is the path of the controls file every test copies instead of config/controls.toml.

  source()                              the workbook a test copies
  copy_to(dst)                          copy it to dst, in the test's temp folder, and return dst
  at(xlsx, status, n, sheet)            n rows at a status on Pipeline or Archive, or at any status for None
  rooms(xlsx, n)                        n rows at Interview
  made(xlsx, n, status, **fields)       n new Pipeline rows with those fields, never the copy's own
  built(xlsx, n, link, parked)          n built rows the submit queue holds, holds for no link, or parks for the owner
  radar(xlsx, n, state, ...)            n Radar rows, open, passed, promoted or any, by found_via, verdict or age
  protocol(xlsx, rules)                 the Protocol rows of those names
  aged(out, day), empty(out)            the two other sources, as the commands below write them
  controls_source()                     the controls file a test copies
  controls_to(dst, values)              copy it to dst, write each switch of values on the copy, and return dst
  switch(copy, values)                  write each switch of values, {dotted key: value}, on a copy
  by_hand(copy, values)                 write them as a hand edit leaves them, a value set refuses among them
  flipped(out, gambling)                a copy with every on and off switch the other way, for TEST_CONTROLS_FROM

A row made here is called <Pipeline or Radar> Made <n>, with the next n no row of the copy holds, and the role
Made Role, so tracker.py never finds it already tracked. A made Pipeline row past Sent carries today as its sent
day, and a made Radar row today as its found day.

Usage
  python3 tests/rows.py aged <out.xlsx> [--day YYYY-MM-DD]   the live tracker as it would stand on that day
  python3 tests/rows.py empty <out.xlsx>                      the kit's empty tracker, as scripts/export_kit.py makes it
  python3 tests/rows.py flipped <out.toml> [--gambling ask|flag|build|skip]
                                                             the live switches with every on and off one turned over

aged copies the live tracker into a temp folder and runs the sweep of tracker.py there, with today set to the day
(2026-12-01 unless given): every role sent 30 days before it with no news closes as NO RESPONSE and moves to Archive.
That sweep is the one change a day writes to the tracker. The age of a Radar row is read when a page is built and
never written. empty writes the workbook a kit ships, by the empty_tracker of scripts/export_kit.py. Both read the
live tracker and never write it, and each checks its sha256 is the same after.

flipped copies the live controls file, or the one TEST_CONTROLS_FROM names, to out. It turns every on and off switch
the other way, and values.gambling to another of its four answers (the next one in ask, flag, build, skip unless
given), each by the code controls.py set runs, on the copy only. It prints each change. No change is counted in
config/map_handled.json, so out is the one file written. A module run with TEST_CONTROLS_FROM at out shows each test
that leaned on a live switch.
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import io
import os
import re
import shutil
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import controls  # noqa: E402
import tracker  # noqa: E402

ENV = "TEST_TRACKER_FROM"
LIVE = ROOT / "job_search_tracker.xlsx"
CONTROLS_ENV = "TEST_CONTROLS_FROM"
CONTROLS = ROOT / "config" / "controls.toml"
DAY = "2026-12-01"  # the day aged writes unless told
ROLE = "Made Role"
WHY = "Made for a test by tests/rows.py: a role found on a board, with no posting text of its own."
SHEETS = ("Pipeline", "Archive")
MADE_AS = {"Pipeline": "SCOUTED", "Archive": "NO RESPONSE"}  # what a row at any status is made as
NOT_YET_SENT = set(tracker.NOT_SENT) | {"PARKED"}  # a made row at any other status carries a sent day
STATES = ("open", "passed", "promoted")


def source():
    """The workbook a test copies: the path TEST_TRACKER_FROM names, else the live tracker."""
    named = os.environ.get(ENV, "").strip()
    if not named:
        return LIVE
    path = Path(named).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{ENV} names {path}, and no workbook is there")
    return path


def copy_to(dst):
    """Copy the workbook source() names to dst, a path in the test's own temp folder, and return dst."""
    dst = Path(dst)
    shutil.copyfile(source(), _guard(dst))
    return dst


def _guard(xlsx):
    """The copy's path, or a stop when it is the live tracker or the workbook tests copy from."""
    path = Path(xlsx).resolve()
    if path in (LIVE.resolve(), source().resolve()):
        raise ValueError(f"{path} is a workbook tests copy from, so rows.py writes only a copy of it")
    return path


def controls_source():
    """The controls file a test copies: the path TEST_CONTROLS_FROM names, else config/controls.toml."""
    named = os.environ.get(CONTROLS_ENV, "").strip()
    if not named:
        return CONTROLS
    path = Path(named).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{CONTROLS_ENV} names {path}, and no controls file is there")
    return path


def _controls_guard(toml):
    """The copy's path, or a stop when it is the live controls file or the one tests copy from."""
    path = Path(toml).resolve()
    if path in (CONTROLS.resolve(), controls_source().resolve()):
        raise ValueError(f"{path} is a controls file tests copy from, so rows.py writes only a copy of it")
    return path


def controls_to(dst, values=None):
    """Copy the controls file controls_source() names to dst, a path in the test's own temp folder, write each switch
    of values on the copy with switch(), and return dst. The copy keeps every switch and comment of the file, so the
    code under test reads a whole file, with the values the test needs."""
    dst = Path(dst)
    shutil.copyfile(controls_source(), _controls_guard(dst))
    controls._load.cache_clear()  # the switches are read once per path, and this path may have been read before
    return switch(dst, values or {})


def switch(copy, values):
    """Write each switch of values, {dotted key: value}, on a copy of the controls file, and return the copy. A value
    is what the switch holds: True or False, a whole number, one line of text or a list. It goes through
    controls.set_value with JOB_CONTROLS at the copy, the code controls.py set and a flip on the Settings tab run, so
    a value they refuse, such as a number outside its limits, stops the test with set's own line. Nothing is counted
    in a map_handled.json, since a test's copy has no flips behind it."""
    path = _controls_guard(copy)
    with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(path)}):
        for key, value in values.items():
            controls.set_value(key, controls.text_of(value))
    return Path(copy)


def by_hand(copy, values):
    """Write each switch of values on a copy of the controls file as a hand edit leaves it, and return the copy. It is
    switch() with the rules of each switch lifted for its writes, so a test can give a reader a value that controls.py
    set and a flip on the Settings tab refuse, such as a time off the two the press timer takes. Only a hand edit
    leaves one, and controls.py check finds it. The value keeps the kind its switch holds, and every other line stays
    as it was."""
    with mock.patch.object(controls, "bad_value", lambda key, v: ""):
        return switch(copy, values)


def flipped(out, gambling=None):
    """Write to out the controls file controls_source() names with every on and off switch the other way, and
    values.gambling at gambling, or at the answer after its own in controls.VALUES. Returns the changes as
    [(key, was, now)], in file order. A refusal writes nothing, so out is never a copy left unflipped."""
    path = _controls_guard(out)
    source = controls_source()
    with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(source)}):  # read only, to know the changes first
        changes = [(key, v, not v) for key, v in controls.switches() if isinstance(v, bool)]
        was = controls.get("values.gambling", str)
    if was not in controls.VALUES:
        raise ValueError(f"values.gambling is {was}, which is none of {', '.join(controls.VALUES)}")
    now = gambling or controls.VALUES[(controls.VALUES.index(was) + 1) % len(controls.VALUES)]
    if now == was:
        raise ValueError(f"values.gambling is {was} already, so name another of {', '.join(controls.VALUES)}")
    changes.append(("values.gambling", was, now))
    shutil.copyfile(source, path)
    controls._load.cache_clear()  # the switches are read once per path, and this path may have been read before
    switch(path, {key: new for key, _, new in changes})
    return changes


@contextlib.contextmanager
def _on(xlsx):
    """tracker.py pointed at the copy, its lock file beside it, and back to where the test pointed it after."""
    path = _guard(xlsx)
    with mock.patch.object(tracker, "XLSX", path), mock.patch.object(tracker, "LOCK", path.with_name(path.name + ".lock")):
        yield path


def _load(xlsx):
    with _on(xlsx):
        return tracker.load()


def _run(xlsx, command, args):
    """One tracker.py command on the copy, in this process. Returns what it printed. A refusal stops the test with
    the command's own line, since a helper asked the tracker for something it does not hold. A lock the command
    took is given back even when it stops, so the test's own commands never find it held."""
    out = io.StringIO()
    held = tracker._lock_fd is not None
    with _on(xlsx), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            tracker.COMMANDS[command](list(args))
        except SystemExit as e:
            raise RuntimeError(f"tracker.py {command} refused on the copy: {e.code}") from None
        finally:
            if not held:
                tracker.unlock()
    return out.getvalue()


def _status(d):
    return str(d.get("status") or "").strip().upper()


def _wanted(status):
    """None for any status, else the statuses that will do, in the order the first is made in."""
    if status is None:
        return None
    return [status.upper()] if isinstance(status, str) else [str(s).upper() for s in status]


def _names(wb, word):
    """The next free number of a made company, <word> Made <n>, across every sheet."""
    pat = re.compile(rf"{word} Made (\d+)$")
    taken = [int(m.group(1)) for name in ("Pipeline", "Archive", "Radar") for d in tracker.rows(wb[name])
             if (m := pat.match(str(d.get("company") or "")))]
    return max(taken, default=0) + 1


def _by_id(xlsx, sheet, ids, key):
    """The rows of sheet whose key is one of ids, fresh from the copy, in the order of ids."""
    found = {str(d.get(key)): d for d in tracker.rows(_load(xlsx)[sheet])}
    return [found[str(i)] for i in ids]


def _add(xlsx, number, status, link=False, next_action="", fields=None):
    """Make one Pipeline row with tracker.py add, with any other fields given. Returns its id."""
    company = f"Pipeline Made {number}"
    args = [f"company={company}", f"role={ROLE}", f"status={status}"]
    if status not in NOT_YET_SENT:
        args.append(f"sent_date={dt.date.today().isoformat()}")
    if link:
        args.append(f"apply_url=https://jobs.example.com/pipeline-made-{number}")
    if next_action:
        args.append(f"next_action={next_action}")
    args += [f"{k}={v}" for k, v in (fields or {}).items()]
    said = _run(xlsx, "add", args)
    return int(said.split("added Pipeline id ")[1].split(":")[0])


def at(xlsx, status=None, n=1, sheet="Pipeline"):
    """n rows at status on Pipeline or Archive, as a list. status is one status, a tuple of statuses any of which
    will do (the first is the one made), or None for any. The copy's own rows come first, in sheet order. The rest
    are made with tracker.py add, then archive for an Archive row."""
    if sheet not in SHEETS:
        raise ValueError(f"at() reads Pipeline or Archive, not {sheet}. A Radar row comes from radar()")
    wants = _wanted(status)
    wb = _load(xlsx)
    have = [d for d in tracker.rows(wb[sheet]) if d.get("id") is not None and (wants is None or _status(d) in wants)][:n]
    if len(have) == n:
        return have
    first, made = _names(wb, "Pipeline"), []
    for k in range(n - len(have)):
        made.append(_add(xlsx, first + k, (wants or [MADE_AS[sheet]])[0]))
        if sheet == "Archive":
            _run(xlsx, "archive", [str(made[-1])])
    return _by_id(xlsx, sheet, [d["id"] for d in have] + made, "id")


def made(xlsx, n=1, status="SCOUTED", **fields):
    """n Pipeline rows made now with tracker.py add, never the copy's own, each with the fields given, such as
    build_slug="Zz Slug". It is for a test that needs a cell of a row left empty. A row of the copy may hold a link
    there, and no command of tracker.py empties a cell that holds a link: the link comes back as the cell's value when
    the workbook is read again. A made row keeps the name rows.py gives it, so fields never name its company or role."""
    named = sorted({"company", "role"} & set(fields))
    if named:
        raise ValueError(f"made() names the company and the role itself, so leave out {', '.join(named)}")
    first = _names(_load(xlsx), "Pipeline")
    ids = [_add(xlsx, first + k, str(status).upper(), fields=fields) for k in range(n)]
    return _by_id(xlsx, "Pipeline", ids, "id")


def rooms(xlsx, n=1):
    """n rows at Interview on Pipeline: the copy's own first, the rest made at Interview with tracker.py add. A row
    of the copy is never moved to make up the count, so a sent row a test holds stays sent."""
    return at(xlsx, "INTERVIEW", n)


def built(xlsx, n=1, link=True, parked=False):
    """n BUILT rows on Pipeline, read by tracker.queue_rows, the rule the submit queue keeps. link=True: rows the
    queue holds, each with its apply link. link=False: rows held for having no apply link. parked=True: rows that
    wait on a step of his (next_action YOURS:) or that he sends himself. The copy's own come first, the rest are
    made with tracker.py add."""
    wb = _load(xlsx)
    ready, waiting, no_url = tracker.queue_rows(wb)
    pool = waiting if parked else ready if link else [d for d in no_url if not d.get("apply_url")]
    have = [d for d in pool if bool(d.get("apply_url")) == bool(link)][:n]
    if len(have) == n:
        return have
    first, made = _names(wb, "Pipeline"), []
    for k in range(n - len(have)):
        made.append(_add(xlsx, first + k, "BUILT", link=link,
                         next_action="YOURS: sign in on the careers site first." if parked else ""))
    return _by_id(xlsx, "Pipeline", [d["id"] for d in have] + made, "id")


def _radar_keeps(d, state, via, not_via, judged, fresh_ids):
    import map_work
    decided, promoted = bool(d.get("decision")), bool(d.get("pipeline_id"))
    now = "promoted" if promoted else "passed" if str(d.get("decision") or "") == "Pass" else "open" if not decided else ""
    if state is not None and now != state:
        return False
    found = str(d.get("found_via") or "").lower()
    if (via is not None and via.lower() not in found) or (not_via is not None and not_via.lower() in found):
        return False
    if judged is not None and (map_work.judged(d) is not None) != judged:
        return False
    return fresh_ids is None or d.get("radar_id") in fresh_ids


def radar(xlsx, n=1, state="open", via=None, not_via=None, judged=None, fresh=None):
    """n Radar rows, as a list. state: open (no decision and not on Pipeline), passed (decision Pass, not on
    Pipeline), promoted (on Pipeline), or None for any state, made open. via keeps the rows whose found_via holds
    those words, and not_via the rows whose found_via does not, both read without case. judged True or False keeps
    the rows with or without a judge's verdict. fresh=True keeps the open rows the page still shows, inside
    find.radar_stale_days. The copy's own rows come first, in sheet order. The rest are made with tracker.py
    radar-add, found today with a link and a why line, then radar-decide, promote or radar-verdict."""
    import map_work
    if state is not None and state not in STATES:
        raise ValueError(f"state is one of {', '.join(STATES)} or None, not {state}")
    if via and not_via and not_via.lower() in via.lower():
        raise ValueError(f"a row found via {via} is never one found not via {not_via}")
    wb = _load(xlsx)
    fresh_ids = {r["id"] for r in map_work.radar_rows(wb)[0]} if fresh else None
    have = [d for d in tracker.rows(wb["Radar"]) if _radar_keeps(d, state, via, not_via, judged, fresh_ids)][:n]
    if len(have) == n:
        return have
    first, have = _names(wb, "Radar"), [d["radar_id"] for d in have]
    for k in range(n - len(have)):
        number = first + k
        args = [f"company=Radar Made {number}", f"role={ROLE}", f"posting_url=https://example.com/jobs/radar-made-{number}",
                "fit=High", f"why_it_fits={WHY}"]
        if via:
            args.append(f"found_via={via}")
        said = _run(xlsx, "radar-add", args)
        if not said.startswith("radar R"):
            raise RuntimeError(f"tracker.py radar-add made no row: {said.strip()}")
        rid = said.split()[1].rstrip(":")
        if judged:
            _run(xlsx, "radar-verdict", [rid, "fit=High", "verdict=clean. Made for a test."])
        if state == "passed":
            _run(xlsx, "radar-decide", [rid, "decision=pass"])
        elif state == "promoted":
            _run(xlsx, "promote", [rid])
        have.append(rid)
    return _by_id(xlsx, "Radar", have, "radar_id")


def protocol(xlsx, rules):
    """The Protocol rows named in rules, as a list in that order. The copy's own come first, and the rest are made
    with tracker.py protocol-set, set today, with a detail that says a test made it."""
    def named(wb):
        return {str(d.get("rule") or "").strip().upper(): d for d in tracker.rows(wb["Protocol"])}
    have = named(_load(xlsx))
    missing = [r for r in rules if r.strip().upper() not in have]
    for r in missing:
        _run(xlsx, "protocol-set", [f"rule={r}", "detail=Made for a test by tests/rows.py."])
    if missing:
        have = named(_load(xlsx))
    return [have[r.strip().upper()] for r in rules]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _clock(day):
    """tracker.py's datetime module with today set to day. A real date still counts as a date for its checks."""
    class Today(type):
        def __instancecheck__(cls, obj):
            return isinstance(obj, dt.date)

    class Date(dt.date, metaclass=Today):
        @classmethod
        def today(cls):
            return day

        @classmethod
        def fromisoformat(cls, text):
            return dt.date.fromisoformat(text)

    return types.SimpleNamespace(date=Date, datetime=dt.datetime, timedelta=dt.timedelta, timezone=dt.timezone)


def _unchanged(before, what):
    if sha(LIVE) != before:
        raise RuntimeError(f"the live tracker changed while {what} ran, so stop and look at it before anything else")


def aged(out, day=DAY):
    """Write to out the live tracker as it would stand on day: tracker.py's sweep run on a copy in a temp folder,
    with today set to day. Returns the sweep's own lines."""
    day = day if isinstance(day, dt.date) else dt.date.fromisoformat(str(day))
    out = Path(out)
    if out.resolve() == LIVE.resolve():
        raise ValueError("aged writes a copy, never the live tracker")
    before = sha(LIVE)
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / LIVE.name
        shutil.copyfile(LIVE, copy)
        with mock.patch.object(tracker, "dt", _clock(day)):
            said = _run(copy, "sweep", [])
        shutil.copyfile(copy, out)
    _unchanged(before, "aged")
    return said


def empty(out):
    """Write to out the kit's empty tracker, by the empty_tracker of scripts/export_kit.py, which a kit build runs."""
    import export_kit
    out = Path(out)
    if out.resolve() == LIVE.resolve():
        raise ValueError("empty writes a new workbook, never the live tracker")
    before = sha(LIVE)
    export_kit.empty_tracker(out)
    _unchanged(before, "empty")


def main(argv=None):
    p = argparse.ArgumentParser(prog="tests/rows.py", description="Write a tracker the tests can copy through TEST_TRACKER_FROM, "
                                                                  "or a controls file they can copy through TEST_CONTROLS_FROM.")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("aged", help="the live tracker as it would stand on a day")
    a.add_argument("out")
    a.add_argument("--day", default=DAY)
    e = sub.add_parser("empty", help="the kit's empty tracker")
    e.add_argument("out")
    f = sub.add_parser("flipped", help="the live switches with every on and off one turned over")
    f.add_argument("out")
    f.add_argument("--gambling", choices=controls.VALUES)
    args = p.parse_args(argv)
    if args.command == "flipped":
        before = sha(CONTROLS)
        try:
            changes = flipped(args.out, args.gambling)
        except ValueError as err:
            p.error(str(err))
        for key, was, now in changes:
            print(f"{key}: was {controls.fmt(was)}, now {controls.fmt(now)}")
        print(f"Wrote {args.out}: the switches of {controls_source()} with these {len(changes)} turned over. "
              f"A test run with {CONTROLS_ENV}={args.out} copies it.")
        if sha(CONTROLS) != before:
            raise RuntimeError("the live controls file changed while flipped ran, so stop and look at it before anything else")
        print(f"The live controls file is unchanged, sha256 {before}.")
        return 0
    before = sha(LIVE)
    if args.command == "aged":
        if not tracker.is_day(args.day):
            p.error("--day is a date such as 2026-12-01")
        said = aged(args.out, args.day)
        print(said.strip())
        print(f"Wrote {args.out}: the live tracker as it would stand on {args.day}.")
    else:
        empty(args.out)
        print(f"Wrote {args.out}: the kit's empty tracker.")
    print(f"The live tracker is unchanged, sha256 {before}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
