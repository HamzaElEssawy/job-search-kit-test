#!/usr/bin/env python3
"""The weekly diagnosis: the week's numbers, and 3 to 7 findings on the work, the writing and the personalisation.

Usage
  python3 scripts/diagnose.py facts                    the week's numbers, one per line, as the session reads them
  python3 scripts/diagnose.py write <findings.json>    check the findings and write the diagnosis for the page
  python3 scripts/diagnose.py promote <finding id>     make one finding an improvement in config/improvements.toml
  python3 scripts/diagnose.py show                     the last diagnosis, one line per finding

Weekly, by the diagnose action of config/actions.toml or the diagnose job of scripts/run_job.py, from the main folder:
  1. python3 scripts/diagnose.py facts prints the numbers of the last 7 days: sends, replies by kind from the
     tracker and from logs/replies/mails.jsonl, reply rates by lane, CV preset, ATS tier and route, Radar judged,
     passed and promoted, presses done and refused, the timers' last runs, builds with and without panel scores
     and reviewer notes, and the AI tells left in the week's outreach files.
  2. Read them with the week's builds, reviewer notes, panel scores, rejections and profile/own_words.md.
  3. Write 3 to 7 findings into one JSON file: a list, or {"findings": [...]}, each with area (work, writing,
     personalisation or system), title, evidence, proposal and part (an id in config/parts.toml). Evidence names
     the numbers it rests on, and the parts by their names on his page, such as the CV builder or Read my mail. A
     proposal is one change. Every text is one plain line with no em dash, double hyphen or semicolon, no file
     path, script, commit, column key or command, and it speaks to him as you, since he reads it on Insights.
  4. python3 scripts/diagnose.py write <file>. It checks each finding, gives it an id dYYYYMMDD-n, computes the
     facts again itself, and writes logs/diagnose/latest.json and logs/diagnose/<YYYY-MM-DD>.json:
     {"week", "made", "facts", "findings": [{"id", "area", "title", "evidence", "proposal", "part", "promoted"}]}.
     No file means no diagnosis yet. A finding written again the same day, by the same title, keeps its id
     and its promoted mark, and an id given that day never names another finding, so a press on it stays true.

The same session then writes the advice about him, by the steps in scripts/advice.py. The diagnosis stays about the
system and the advice about him, and write ends by naming that next step.

promote takes a finding of latest.json and appends an [[improvement]] to config/improvements.toml with the next
id no improvement has had, in the file or in archive/improvements.md, its part, its title, gains from the
proposal, source "weekly diagnosis <date>" and added today. It marks the finding promoted with that id, in
latest.json and the dated copy, and refuses a finding promoted already. The page's Make it an improvement
press runs it. Nothing here writes the tracker, and nothing reads his mail: mails.jsonl is what /replies wrote.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls  # noqa: E402
import map_work  # noqa: E402
import run_job  # noqa: E402

AREAS = ("work", "writing", "personalisation", "system")
FIELDS = ("area", "title", "evidence", "proposal", "part")
LIMITS = {"title": 120, "evidence": 600, "proposal": 400}
FEWEST, MOST = 3, 7
FINDING_ID = re.compile(r"d\d{8}-\d{1,2}")
BANNED = ("—", "–", "--", ";")  # em dash, en dash, double hyphen, semicolon
DAYS = 7
ARCHIVE = ROOT / "archive" / "improvements.md"


def logs_dir():
    return run_job.LOGS / "diagnose"


def latest_path():
    return logs_dir() / "latest.json"


def week_of(day):
    y, w, _ = day.isocalendar()
    return f"{y}-W{w:02d}"


def _day(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _in_week(v, today):
    d = _day(v)
    return d is not None and 0 <= (today - d).days < DAYS


def _safe(facts, name, fn):
    """One fact, or a short line saying why it could not be read, so one broken source never stops the rest."""
    try:
        value = fn()
    except Exception as e:  # noqa: BLE001 a fact is advice, never a gate
        value = f"could not read: {type(e).__name__}"
    if isinstance(value, dict):
        facts.update({f"{name}, {k}": v for k, v in value.items()})
    else:
        facts[name] = value


def mails(today):
    """The mail lines /replies wrote this week, from logs/replies/mails.jsonl. A mail he said is about none of his roles
    (replies.NO_ROLE, his None of these) is left out, so it counts in no number of his week."""
    import replies
    p = run_job.LOGS / "replies" / "mails.jsonl"
    out = []
    for line in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if isinstance(m, dict) and _in_week(m.get("date"), today) and not m.get(replies.NO_ROLE):
            out.append(m)
    return out


def facts(today=None):
    """The week's numbers as {name: number or short text}. Each is read from a file the system already writes."""
    import tracker
    today = today or dt.date.today()
    wb = tracker.load()
    rows = [d for s in ("Pipeline", "Archive") for d in tracker.rows(wb[s])]
    built = [d for d in rows if _in_week(d.get("date_added"), today) and (d.get("cv_file") or d.get("build_slug"))]
    out = {}
    _safe(out, "sends", lambda: sum(_in_week(d.get("sent_date"), today) for d in rows))
    _safe(out, "builds", lambda: len(built))
    _safe(out, "builds with panel scores", lambda: sum(bool(d.get("panel_scores")) for d in built))
    _safe(out, "builds with no reviewer note", lambda: sum(not map_work._reviewer(d.get("notes")) for d in built))
    _safe(out, "rows moved this week", lambda: {s.lower(): sum(str(d.get("status") or "").upper() == s and _in_week(d.get("last_update"), today)
                                                               for d in rows) for s in ("REPLIED", "INTERVIEW", "REJECTED")})

    def by_kind():
        got = {}
        for m in mails(today):
            got[str(m.get("kind") or "other")] = got.get(str(m.get("kind") or "other"), 0) + 1
        return got or {"none": 0}
    _safe(out, "mails read", by_kind)

    def rates():
        got = {}
        for t in tracker.outcome_tables(wb)["tables"]:
            for name, sends, positive, rejected in t["rows"]:
                if sends:
                    got[f"{t['title'].lower()} {name}"] = f"{positive} of {sends} positive, {rejected} rejected"
        return got
    _safe(out, "reply rate", rates)

    def radar():
        r = tracker.rows(wb["Radar"])
        return {"open": sum(not d.get("decision") and not d.get("pipeline_id") for d in r),
                "judged this week": sum(str(d.get("why_it_fits") or "").startswith("Judged ")
                                        and _in_week(str(d["why_it_fits"])[7:17], today) for d in r),
                "promoted this week": sum(bool(d.get("pipeline_id")) and any(str(p.get("id")) == str(d["pipeline_id"])
                                          and _in_week(p.get("date_added"), today) for p in rows) for d in r)}
    _safe(out, "radar", radar)

    def presses():
        week = [e for e in map_work.ledger() if _in_week(e.get("started"), today)]
        got = {s: sum(e.get("status") == s for e in week) for s in ("done", "failed", "refused")}
        got["passed"] = sum(e.get("action") == "radar-pass" and e.get("status") == "done" for e in week)
        got["refused as too old"] = sum(str(e.get("summary") or "").startswith("It is too old") for e in week)
        return got
    _safe(out, "presses", presses)
    _safe(out, "last run", lambda: {job: run_job.last_run(job) for job in run_job.JOBS})

    def tells():
        import build_cv
        files = sorted({str(d["outreach_file"]) for d in built if d.get("outreach_file")})
        found = [f for f in files if (ROOT / f).exists()]
        return {"files read": len(found), "found": sum(len(build_cv.tells(ROOT / f)) for f in found)}
    _safe(out, "ai tells in outreach", tells)
    return out


ENGINE_WORDS = re.compile(r"[\w./~-]+\.(?:py|md|json|jsonl|toml|tsv|tex|html)\b|(?:^|\s)/[a-z][a-z-]+\b|\bcommit [0-9a-f]{7,}\b|"
                          r"\b[a-z]+_[a-z_]+\b", re.I)
THIRD_PERSON = re.compile(r"\b(?:he|his|him|himself)\b", re.I)


def _bad_text(v, limit):
    if not isinstance(v, str) or not v.strip():
        return "is missing"
    if "\n" in v.strip() or len(v) > limit:
        return f"must be one line of at most {limit} characters"
    hit = next((b for b in BANNED if b in v), None)
    if hit:
        return "holds an em dash, a double hyphen or a semicolon, which he never reads"
    if ENGINE_WORDS.search(v):
        return "names a file, a command, a commit or a column. Name the part as his page does"
    if THIRD_PERSON.search(v):
        return "speaks of him as he. Write it to him, as you"
    return ""


def parts():
    return {p["id"] for p in map_work.parts()}


def check(findings, day):
    """The findings, checked and numbered. Raises SystemExit with one line on the first that does not fit."""
    if isinstance(findings, dict):
        findings = findings.get("findings")
    if not isinstance(findings, list) or not FEWEST <= len(findings) <= MOST:
        raise SystemExit(f"write takes {FEWEST} to {MOST} findings, as a list or under findings")
    known, out = parts(), []
    for n, f in enumerate(findings, 1):
        where = f"finding {n}"
        if not isinstance(f, dict):
            raise SystemExit(f"{where} is not an object")
        extra = set(f) - set(FIELDS) - {"id", "promoted"}
        if extra:
            raise SystemExit(f"{where}: unknown field {', '.join(sorted(extra))}")
        if f.get("area") not in AREAS:
            raise SystemExit(f"{where}: area is one of {', '.join(AREAS)}")
        if f.get("part") not in known:
            raise SystemExit(f"{where}: part {str(f.get('part'))[:40]!r} is not in config/parts.toml")
        for k, limit in LIMITS.items():
            why = _bad_text(f.get(k), limit)
            if why:
                raise SystemExit(f"{where}: {k} {why}")
        if " ".join(f["title"].split()) in {x["title"] for x in out}:
            raise SystemExit(f"{where}: its title is the title of another finding")
        out.append({"id": f"d{day.strftime('%Y%m%d')}-{n}", "area": f["area"], "title": " ".join(f["title"].split()),
                    "evidence": " ".join(f["evidence"].split()), "proposal": " ".join(f["proposal"].split()),
                    "part": f["part"], "promoted": ""})
    return out


def _write_json(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=f".{p.name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def read_latest():
    """latest.json, or None when no diagnosis was written yet."""
    try:
        d = json.loads(latest_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError as e:
        raise SystemExit(f"{controls.rel(latest_path())} is not JSON: {e}")
    if not isinstance(d, dict) or not isinstance(d.get("findings"), list):
        raise SystemExit(f"{controls.rel(latest_path())} holds no findings")
    return d


def cmd_facts(args, today=None):
    if args:
        return usage()
    today = today or dt.date.today()
    got = facts(today)
    print(f"Facts of the 7 days to {today.isoformat()}, week {week_of(today)}:")
    for k, v in got.items():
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
    try:
        before = json.loads(dated.read_text(encoding="utf-8")) if dated.exists() else {}
    except ValueError:
        before = {}
    earlier = [f for f in before.get("findings", []) if isinstance(f, dict) and isinstance(f.get("id"), str)]
    kept = {f.get("title"): (f["id"], f.get("promoted", "")) for f in earlier}
    taken = {f["id"] for f in earlier}  # an id once given today never names another finding
    for f in found:
        if f["title"] in kept:
            f["id"], f["promoted"] = kept[f["title"]]
    n = 0
    for f in found:
        if f["title"] in kept:
            continue
        n += 1
        while f"d{today.strftime('%Y%m%d')}-{n}" in taken:
            n += 1
        f["id"] = f"d{today.strftime('%Y%m%d')}-{n}"
        taken.add(f["id"])
    data = {"week": week_of(today), "made": now.strftime("%Y-%m-%d %H:%M"), "facts": facts(today), "findings": found}
    _write_json(dated, data)
    _write_json(latest_path(), data)
    print(f"Wrote {len(found)} findings for week {data['week']} to {controls.rel(latest_path())} and {dated.name}.")
    print("Next, the advice about him: python3 scripts/advice.py facts, then python3 scripts/advice.py write <cards file>.")
    return 0


def used_ids():
    """Every improvement id the system has given: in config/improvements.toml and in archive/improvements.md."""
    with open(map_work.IMPROVEMENTS_FILE, "rb") as f:
        ids = {r["id"] for r in tomllib.load(f).get("improvement", [])}
    if ARCHIVE.exists():
        ids |= set(re.findall(r"\bi\d{2,3}\b", ARCHIVE.read_text(encoding="utf-8")))
    return ids


def next_id():
    n = max((int(i[1:]) for i in used_ids()), default=0) + 1
    return f"i{n:02d}"


def cmd_promote(args, today=None):
    if len(args) != 1 or not FINDING_ID.fullmatch(args[0]):
        print("promote takes one finding id, such as d20261103-2", file=sys.stderr)
        return 2
    fid, today = args[0], today or dt.date.today()
    data = read_latest()
    if data is None:
        print("No diagnosis yet, so there is no finding to promote.", file=sys.stderr)
        return 1
    f = next((x for x in data["findings"] if isinstance(x, dict) and x.get("id") == fid), None)
    if f is None:
        print(f"{fid} is not a finding of the last diagnosis.", file=sys.stderr)
        return 1
    if f.get("promoted"):
        print(f"{fid} is already improvement {f['promoted']}, so nothing changed.")
        return 0
    if f.get("part") not in parts():
        print(f"{fid} names part {f.get('part')!r}, which left config/parts.toml.", file=sys.stderr)
        return 1
    iid = next_id()
    made = str(data.get("made") or today.isoformat())[:10]
    block = "\n".join([
        "", "[[improvement]]", f'id = "{iid}"', f"part = {controls.toml_string(f['part'])}",
        f"title = {controls.toml_string(f['title'])}", f"gains = {controls.toml_string(f['proposal'])}",
        f"test = {controls.toml_string('The weekly diagnosis after it ships reads the same facts again. ' + f['evidence'])}",
        f"source = {controls.toml_string('weekly diagnosis ' + made)}", f'added = "{today.isoformat()}"', ""])
    p = map_work.IMPROVEMENTS_FILE
    text = p.read_text(encoding="utf-8")
    p.write_text(text.rstrip("\n") + "\n" + block, encoding="utf-8")
    try:
        map_work.improvements()
    except SystemExit as e:  # never leave a file the page cannot read
        p.write_text(text, encoding="utf-8")
        print(f"promote: the improvement did not fit, nothing changed: {e}", file=sys.stderr)
        return 1
    f["promoted"] = iid
    _write_json(latest_path(), data)
    dated = logs_dir() / f"{made}.json"
    if dated.exists():
        try:
            copy = json.loads(dated.read_text(encoding="utf-8"))
            for x in copy.get("findings", []):
                if isinstance(x, dict) and x.get("id") == fid:
                    x["promoted"] = iid
            _write_json(dated, copy)
        except ValueError:
            pass
    print(f"{fid} is now improvement {iid}: {f['title']}")
    return 0


def cmd_show(args):
    if args:
        return usage()
    data = read_latest()
    if data is None:
        print("No diagnosis yet.")
        return 0
    print(f"Week {data.get('week')}, made {data.get('made')}:")
    for f in data["findings"]:
        print(f"{f.get('id')} {f.get('area')}: {f.get('title')}{' (improvement ' + f['promoted'] + ')' if f.get('promoted') else ''}")
    return 0


def usage():
    print(__doc__.strip(), file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    cmds = {"facts": cmd_facts, "write": cmd_write, "promote": cmd_promote, "show": cmd_show}
    if not argv or argv[0] not in cmds:
        return usage()
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
