#!/usr/bin/env python3
"""Move a person's records from an older kit into this newer one, so a newer kit needs no new setup (improvement i23).

Usage
  python3 scripts/kit_update.py from <old kit folder>

Run it in the folder of the new kit, fresh from its zip, with the folder of the older kit that was set up. It writes
only in this folder. The old folder is read and never written, so it stays as it was until its owner removes it.

How the old kit came. config/kit_manifest.json, which scripts/export_kit.py writes into each kit, holds the day the
kit was made, the sha256 of each file as it shipped and the text of each file merged below. A kit made before the
manifest has none, so its first commit stands in: setup's Step 6 commits the folder as it came, as Kit installed,
before it writes the profile. A kit with neither is refused, since nothing tells the person's change from the kit's.

What moves, file by file
  - The records stay the person's: the tracker, their profile and canon, the CVs, letters, documents, network, tasks,
    logs, the day each timer was made, the counts of their switches (config/map_handled.json), setup's draft and the
    app's settings for this folder. A record still as its manifest says it shipped takes the new kit's copy. A record
    the new kit ships a new copy of, where the person changed theirs, stays theirs, and the new copy goes to
    dist/kit_update/<day>/, unless both changes merge by lines (below). By a first commit, which holds what setup wrote
    before it too, every record stays theirs.
  - Each engine file takes the new kit's copy, unless the person changed it since it shipped and the kit did not, when
    it stays theirs. Engine is each file the kit ships that is no record and no file merged below: the scripts, tests,
    commands, skills and page sources among them (is_engine). One both changed, or one they changed that the new kit
    no longer has, is as the new kit has it, so the newer engine never runs beside an older file of its own (found by
    the breaker of T27 session 5), and their copy goes to the folder kept from your older kit (KEPT), named in one
    line. There a copy the Claude app could load, each file under a .claude folder and each CLAUDE.md or
    CLAUDE.local.md, ends in .txt (kept_as), so no older skill, command, setting or instruction acts beside the newer
    one (F26 of T27 session 5). So does each .gitignore and .gitattributes, which the record of changes reads its rules
    from in any folder, so no line of theirs acts on the kept copies there (H2 of T27 session 5).
    A file of their own the kit never shipped comes over.
  - A file of the kit's own and a record both changed, each in other lines, keep both changes (improvement i26). The
    two copies are merged by lines from the file as the older kit shipped it, the way the record of changes merges
    two versions (git merge-file, by_lines). That file is its text in the manifest, else the file in the older kit's
    first commit when its sha256 is the one the manifest names (as_shipped). A kit made before the manifest has its
    first commit, which serves for the files of the kit's own only. The merged file must still read as its kind: a
    .py file compiles, a .json file and a .toml file load. The merge is the file that runs, with no copy kept beside
    it, and the report names it once. With no file as it shipped, a line both changed or a merge that does not read,
    the file goes as above. The merge runs in a folder of its own in the computer's temp folder, never in either kit.
  - An older kit's scripts/run_job.py held the day each timer was made in its JOBS, as its setup wrote it then. Those
    lines are setup's, not a change of the person's (without_made). Each day, with the press timer's time then, moves
    into config/timers.toml, which the newer engine reads, and a day the file holds already stays (timer_days). A
    file of theirs that cannot take a day keeps its text, and a line names the day. The switch How often the press
    timer runs then takes the time the timer was made with, when it takes that time and the person never set it, so the
    page asks no new time of a timer that runs fine. Another time leaves the switch, named in one line (timer_switch,
    F27 of T27 session 5).
  - The switches: the new kit's file, with each value the person changed set again where the new file still has the
    switch, by the code controls.py set runs. A carried value is no new change, so config/map_handled.json counts
    none and a flip saved on the page before the update still applies. A switch that left is named, and so is each
    value the new kit no longer takes, with the reason it gives, in plain words (refused_why).
  - The sections of kit/export.toml [[section]] whose body is the person's own, such as the answer bank: when they
    changed only those, the new kit's file takes their words under each heading. When they changed the file elsewhere
    too and so did the new kit, the new kit's file still takes their words under each heading, and their whole copy
    goes to the folder kept from your older kit. When a heading they wrote under left the new kit's file, the file
    stays theirs, its new copy goes to dist/kit_update/<day>/ and the line Kept names it, once. So does a file merged
    by line, card or switch whose text as it shipped is not known.
  - The company boards, config/boards/*.txt: the new kit's lines, without each company the person took off, with each
    one they added, by its slug, and with their line for a company they changed.
  - The Setup cards: the new kit's cards, without each one the person has done (setup removes a card once its step is
    done), and with each card of their own. The decision cards: the person's file, answered cards and all, with each
    card the new kit added.
  - config/report.toml and the manifest stay the new kit's.
  - The record of changes, .git, comes over whole. The tracker gets the new kit's columns (tracker.py migrate). Then
    every file the update changed is committed, by path, as Kit updated to <day>, the day the new kit was made.
It prints what came over and the one step left: build the page and publish it to the same link, naming no
capabilities, so the page keeps the four it has. A timers file whose days do not read is named in one line, and the
move still ends (made_line).

Before any write it refuses a folder here that is no new kit (it holds a name, a record of changes or no manifest),
an old folder that is no kit or was never set up, the same folder twice, a folder inside the other and an old kit
made after this one. When a step fails after the first write, it says which, and the new kit is unzipped again.
"""
import argparse
import ast
import datetime as dt
import filecmp
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import controls  # noqa: E402
import export_kit  # noqa: E402

TRACKER = "job_search_tracker.xlsx"
CONTROLS = "config/controls.toml"
SETUP = "config/setup.toml"
EYES = "config/eyes.toml"
ME = "config/me.toml"
TIMERS = "config/timers.toml"
BOARDS = "config/boards/*.txt"
SAVED = "dist/kit_update"
# The person's own copy of an engine file the new kit changed too, in a folder named in their words, a number after
# its name when an earlier move made one (kept_folder). It is committed with the rest, so their change stays on record.
KEPT = "kept from your older kit"
# The names the Claude app reads as an instruction in any folder it works in, whatever their case. A file under a
# .claude folder it reads as a skill, a command, an agent, a hook or a setting. A kept copy of either ends in .txt (kept_as).
APP_READS = ("claude.md", "claude.local.md")
# The names the record of changes reads its rules from in any folder, whatever their case. A kept copy of one ends in
# .txt too (kept_as), so its lines never act on the kept copies beside it (H2 of T27 session 5).
GIT_READS = (".gitignore", ".gitattributes")
RUN_JOB = "scripts/run_job.py"
PICKUP = "pickup"   # the press timer, the one job whose time [every] of config/timers.toml holds
EVERY_KEY = "schedule.pickup.every"   # its switch, How often the press timer runs on the page (timer_switch)
# A made line of JOBS in an older kit's scripts/run_job.py, which its setup wrote and its export dropped, and the forms
# scripts/run_job.py reads a day and the press timer's time in (DAY and EVERY there).
MADE_LINE = re.compile(rb"""^[ \t]*["']made["'][ \t]*:[ \t]*["']\d{4}-\d{2}-\d{2}["'][ \t]*,?[ \t]*(?:\r?\n|\Z)""", re.M)
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
EVERY = re.compile(r"every \d{1,2} hours? from \d{2}:\d{2} to \d{2}:\d{2}")
# Written for each kit, so always the new kit's: the report address and the manifest.
NEW_ALWAYS = (export_kit.REPORT_FILE, export_kit.MANIFEST_FILE)
# The engine files a kit writes from a template of its own (MUST_TEMPLATE of export_kit.py) that hold no record of the
# person: the guides, the start step, the tools and the CV check. They move as the other engine files do.
KIT_OWN = ("CLAUDE.md", "README.md", ".claude/settings.json", ".claude/hooks/start.sh", "scripts/install_tools.sh",
           "scripts/install_tools.py", "scripts/kit_path.sh", "scripts/cv_analysis.py", "scripts/report.py", ".gitattributes",
           ".claude/skills/job-application-assistant/10-cv-analysis.md")
# The person's records: each file of these folders but the kit's own notes there, and these files.
RECORD_DIRS = ("cv/", "cover_letters/", "documents/", "network/", "tasks/", "job_scraper/", "logs/")
KIT_NOTES = ("*.gitkeep", "documents/README.md", "network/README.md", "cover_letters/cover.cls", "cover_letters/OpenFonts/*")
RECORD_FILES = tuple(sorted({TRACKER, "profile/stories.md", "profile/cv_analysis.md", "config/map_handled.json", TIMERS,
                             "config/setup_draft.toml", ".claude/settings.local.json"}
                            | (set(export_kit.MUST_TEMPLATE) - set(KIT_OWN) - {SETUP, EYES})))
# Never read: the record of changes comes over whole on its own, and the rest a run makes again.
SKIP_TOP = (".git", "dist", ".venv", ".worktrees")
SKIP_DIRS = ("__pycache__",)
SKIP_NAMES = ("*.pyc", "*.lock", "*.tmp")
# What points git at another folder than the one named, so a run in a session that set one still reads its own.
GIT_PLACES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
              "GIT_COMMON_DIR", "GIT_NAMESPACE")
# The switches, cards and tracker a test or a session can point the scripts at: a run reads this folder's own.
REDIRECTS = ("JOB_", "TRACKER_", "FIND_", "TEST_")


class Refused(SystemExit):
    """A reason the update does not start, or stopped. Exits 1 with its line."""

    def __init__(self, line):
        super().__init__(1)
        self.line = line


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(REDIRECTS) and k not in GIT_PLACES}


def git(folder, *args, data=None):
    """git in folder, its pathspecs read as plain names, writing no lock or index refresh where it only reads."""
    return subprocess.run(["git", "--no-optional-locks", "--literal-pathspecs", "-C", str(folder), *args], input=data,
                          capture_output=True, env=clean_env())


def is_record(rel):
    if rel in RECORD_FILES:
        return True
    return rel.startswith(RECORD_DIRS) and not any(fnmatch.fnmatchcase(rel, p) for p in KIT_NOTES)


def is_engine(rel):
    """True for a file whose new copy is the one that runs when the person changed it too: each file that is no record
    and no file merged by line, card or switch. A file of sections is one too, once its sections are merged (merged)."""
    return not is_record(rel) and rel not in (CONTROLS, SETUP, EYES) and not fnmatch.fnmatchcase(rel, BOARDS)


def kept_folder(olds):
    """The folder the person's own copies go to: KEPT, or KEPT with a number when the old folder holds one already."""
    n, name = 1, KEPT
    while any(rel == name or rel.startswith(name + "/") for rel in olds):
        n += 1
        name = f"{KEPT} {n}"
    return name


def app_loads(rel):
    """True for a file the Claude app could load where it lies: each file under a .claude folder, and each CLAUDE.md or
    CLAUDE.local.md (APP_READS). A Mac finds a name whatever its case, so the case does not count."""
    parts = rel.lower().split("/")
    return ".claude" in parts or parts[-1] in APP_READS


def git_reads(rel):
    """True for a file the record of changes reads its rules from in the folder it lies in (GIT_READS), whatever its case."""
    return rel.lower().split("/")[-1] in GIT_READS


def kept_as(rel):
    """Where the person's copy of rel goes in the kept folder: at rel, with .txt after it when the Claude app could load
    it there beside the newer copy, or the record of changes would read its rules from it, so nothing loads or reads it."""
    return rel + ".txt" if app_loads(rel) or git_reads(rel) else rel


def without_made(data):
    """An older kit's scripts/run_job.py without the made lines its setup wrote in JOBS, so a copy they alone changed
    reads as it shipped, since that kit's export dropped them."""
    return None if data is None else MADE_LINE.sub(b"", data)


def _jobs_table(text):
    """The dict of JOBS = {...} at the top level of a scripts/run_job.py, read as text and never run, or None."""
    try:
        tree = ast.parse(text or "")
    except (SyntaxError, ValueError):
        return None
    return next((n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)
                 and any(isinstance(t, ast.Name) and t.id == "JOBS" for t in n.targets)), None)


def jobs_of(text):
    """The names of the jobs of a scripts/run_job.py, in its order, or none when it does not read."""
    table = _jobs_table(text)
    return [k.value for k in table.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)] if table else []


def is_day(s):
    if not isinstance(s, str) or not DAY.fullmatch(s):
        return False
    try:
        dt.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def timer_days(text, known):
    """({job: day}, {job: time}) of an older kit's scripts/run_job.py, whose JOBS held the day each timer was made as
    made and the press timer's time as when. A job of known with a day as YYYY-MM-DD comes over, and the press timer's
    time when it reads as every N hours from HH:MM to HH:MM. Read as text, never run."""
    table = _jobs_table(text)
    days, every = {}, {}
    for k, v in (zip(table.keys, table.values) if table else []):
        if not (isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value in known and isinstance(v, ast.Dict)):
            continue
        spec = {a.value: b.value for a, b in zip(v.keys, v.values)
                if isinstance(a, ast.Constant) and isinstance(b, ast.Constant) and isinstance(b.value, str)}
        if is_day(spec.get("made")):
            days[k.value] = spec["made"]
            if k.value == PICKUP and EVERY.fullmatch(spec.get("when", "")):
                every[k.value] = spec["when"]
    return days, every


def _add_line(lines, table, entry):
    """Add entry after the last key line of [table] in a TOML file's lines, or right under its head, or a new table at
    the end."""
    head = next((i for i, x in enumerate(lines) if re.fullmatch(rf"\s*\[{table}\]\s*(#.*)?", x)), None)
    if head is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ([""] if lines else []) + [f"[{table}]", entry, ""]
        return
    end = next((i for i in range(head + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    keys = [i for i in range(head + 1, end) if re.match(r"\s*[A-Za-z0-9_-]+\s*=", lines[i])]
    lines.insert((keys[-1] if keys else head) + 1, entry)


def with_timers(text, days, every):
    """The text of config/timers.toml with each day of days it lacks in [made], and the time of every for each job whose
    day it adds in [every]. A line the file holds stays as it is, so a day there already wins, and its comments stay."""
    have = tomllib.loads(text) if text.strip() else {}
    made = have.get("made") if isinstance(have.get("made"), dict) else {}
    was = have.get("every") if isinstance(have.get("every"), dict) else {}
    add = {job: day for job, day in days.items() if job not in made}
    if not add:
        return text
    lines = text.split("\n")
    for job, day in add.items():
        _add_line(lines, "made", f'{job} = "{day}"')
    for job in [j for j in add if j in every and j not in was]:
        _add_line(lines, "every", f'{job} = "{every[job]}"')
    return "\n".join(lines)


def timer_switch(timers, mine, base, kit):
    """(the time the press timer's switch takes, or "", the line that says so, or ""). timers is the text of
    config/timers.toml as the move leaves it, mine, base and kit the person's switches file, the older kit's as it
    shipped (None when not known) and the new kit's. The app's task runs on the time a made timer was made with, and the
    page offers Set it up for me while the switch asks another (run_job.retime). So that time goes into the switch when
    the switch takes it, and another time leaves the switch, each named in one line. A switch the person set stays
    theirs, since the page asked their time of the timer before the move too."""
    try:
        d = tomllib.loads(timers)
    except tomllib.TOMLDecodeError:
        return "", ""
    made, every = d.get("made"), d.get("every")
    ran = every.get(PICKUP) if isinstance(made, dict) and made.get(PICKUP) and isinstance(every, dict) else None
    now = dict(controls.switches(tomllib.loads(kit))) if isinstance(ran, str) and kit else {}
    if EVERY_KEY not in now or controls.same(now[EVERY_KEY], ran):
        return "", ""
    have = dict(controls.switches(tomllib.loads(mine))) if mine else {}
    shipped = dict(controls.switches(tomllib.loads(base))) if base else {}
    if EVERY_KEY in have and not (EVERY_KEY in shipped and controls.same(shipped[EVERY_KEY], have[EVERY_KEY])):
        return "", ""
    if not controls.bad_value(EVERY_KEY, ran):
        return ran, f"Press timer: your older kit made it to run {ran}, so How often the press timer runs takes that time."
    return "", (f"Press timer: your older kit made it to run {ran}. How often the press timer runs does not take that "
                f"time, so it stays at {now[EVERY_KEY]}.")


def files_of(folder):
    """The relative paths of the files of a kit folder an update reads, sorted."""
    out = []
    for top, dirs, names in os.walk(folder):
        here = Path(top).relative_to(folder).as_posix()
        here = "" if here == "." else here + "/"
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (here == "" and d in SKIP_TOP)]
        out += [here + n for n in names if n not in export_kit.JUNK and not any(fnmatch.fnmatchcase(n, p) for p in SKIP_NAMES)]
    return sorted(out)


def read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _text(path):
    """The text of a file, or None when it is not there or is no text."""
    data = read(path)
    try:
        return None if data is None else data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def owner_name(folder):
    try:
        return str(tomllib.loads((folder / ME).read_text(encoding="utf-8")).get("owner", {}).get("name", "")).strip()
    except (FileNotFoundError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return ""


def made_of(folder):
    """The day a kit was made, by its manifest or its report file, or "" when neither says."""
    try:
        made = json.loads((folder / export_kit.MANIFEST_FILE).read_text(encoding="utf-8")).get("made")
        if made:
            return str(made)
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        pass
    try:
        return str(tomllib.loads((folder / export_kit.REPORT_FILE).read_text(encoding="utf-8")).get("made", ""))
    except (FileNotFoundError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return ""


class Base:
    """How the old kit came. has(rel) is true for a file it shipped, same(rel, data) when data is that file as it
    shipped, and text(rel) its text then, when known. exact is false for a first commit, which holds what setup wrote
    before it too, such as the CV and its analysis."""

    def __init__(self, how, shas, hasher, texts=None, reader=None, exact=True, blobs=None):
        self.how, self.shas, self.hasher, self.texts, self.reader = how, shas, hasher, texts or {}, reader
        self.exact, self.blobs = exact, blobs

    def has(self, rel):
        return rel in self.shas

    def same(self, rel, data):
        return data is not None and rel in self.shas and self.hasher(data) == self.shas[rel]

    def text(self, rel):
        if rel in self.texts:
            return self.texts[rel]
        if self.reader and rel in self.shas:
            return self.reader(rel)
        return None

    def blob(self, rel):
        """The bytes of rel as the first commit holds it, or None when this is no first commit or it holds no rel."""
        return self.blobs(rel) if self.blobs and rel in self.shas else None


def manifest_base(old):
    try:
        data = json.loads((old / export_kit.MANIFEST_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        return None
    return Base(f"its manifest of {data.get('made')}", data["files"], lambda b: hashlib.sha256(b).hexdigest(),
                texts=data.get("texts") if isinstance(data.get("texts"), dict) else {})


def first_commit_base(old):
    """The old kit as its first commit holds it, which setup makes of the folder as it came."""
    if not (old / ".git").is_dir() or not shutil.which("git"):
        return None
    r = git(old, "rev-list", "--max-parents=0", "HEAD")
    roots = r.stdout.decode().split()
    if r.returncode or not roots:
        return None
    root = roots[-1]
    r = git(old, "ls-tree", "-r", "-z", "--full-tree", root)
    if r.returncode:
        return None
    shas = {}
    for entry in r.stdout.decode("utf-8", "surrogateescape").split("\0"):
        meta, _, rel = entry.partition("\t")
        if rel and meta.split()[1:2] == ["blob"]:
            shas[rel] = meta.split()[2]
    form = git(old, "rev-parse", "--show-object-format").stdout.decode().strip() or "sha1"
    algo = hashlib.sha256 if form == "sha256" else hashlib.sha1
    day = git(old, "show", "-s", "--format=%cs", root).stdout.decode().strip()

    def blobs(rel):
        out = git(old, "cat-file", "blob", shas[rel])
        return out.stdout if out.returncode == 0 else None

    def reader(rel):
        data = blobs(rel)
        return None if data is None else data.decode("utf-8")

    return Base(f"its first commit of {day}", shas, lambda b: algo(b"blob %d\0" % len(b) + b).hexdigest(), reader=reader,
                exact=False, blobs=blobs)


def as_shipped(rel, base, first):
    """The bytes of rel as the older kit shipped it, or None when not known: its text in the manifest, else the file in
    the first commit (first), each taken only when its sha is the one base names for it. By a manifest that is its
    sha256, and by a first commit the commit itself, so a file setup wrote before that commit is never read as shipped."""
    text = base.texts.get(rel)
    data = text.encode("utf-8") if isinstance(text, str) else (first.blob(rel) if first is not None else None)
    return data if base.same(rel, data) else None


def reads_as_its_kind(rel, data):
    """True when data is text and reads as its kind: a .py file compiles, a .json file and a .toml file load."""
    try:
        text = data.decode("utf-8")
        if rel.endswith(".py"):
            compile(text, rel, "exec")
        elif rel.endswith(".json"):
            json.loads(text)
        elif rel.endswith(".toml"):
            tomllib.loads(text)
    except (UnicodeDecodeError, SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    return True


def by_lines(rel, mine, shipped, kit):
    """The merge by lines of the person's copy and the new kit's from the file as it shipped, the way the record of
    changes merges two versions (git merge-file), or None when any is not known or no text, a line both changed
    makes a conflict, or the merge no longer reads as its kind (reads_as_its_kind). It runs in a folder of its own in
    the computer's temp folder, so neither kit folder is written (improvement i26)."""
    if None in (mine, shipped, kit) or not shutil.which("git"):
        return None
    try:
        for data in (mine, shipped, kit):
            data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    with tempfile.TemporaryDirectory(prefix="kit_update_") as tmp:
        for name, data in (("yours", mine), ("shipped", shipped), ("newer", kit)):
            (Path(tmp) / name).write_bytes(data)
        r = subprocess.run(["git", "merge-file", "-p", "-q", "yours", "shipped", "newer"], cwd=tmp, capture_output=True,
                           env=clean_env())
    return r.stdout if r.returncode == 0 and reads_as_its_kind(rel, r.stdout) else None


def entries(text):
    """{slug: line} of a board file: each line that is not empty and not a comment, by the slug before its |."""
    out = {}
    for line in text.split("\n"):
        if line.strip() and not line.lstrip().startswith("#"):
            out.setdefault(line.split("|")[0].strip(), line)
    return out


def merge_board(mine, base, kit):
    """(text, took off, added): the new kit's lines without each company the person took off, with their line for a
    company they changed, and with each one they added at the end."""
    have, shipped, now = entries(mine), entries(base), entries(kit)
    gone = set(shipped) - set(have)
    changed = {s: line for s, line in have.items() if s in shipped and line != shipped[s]}
    added = [line for s, line in have.items() if s not in shipped and s not in now]
    out = []
    for line in kit.split("\n"):
        slug = line.split("|")[0].strip() if line.strip() and not line.lstrip().startswith("#") else None
        if slug in gone:
            continue
        out.append(changed.get(slug, line))
    while out and out[-1] == "":
        out.pop()
    text = "\n".join(out + added) + "\n"
    return text, len(gone & set(now)), len([line for s, line in have.items() if s not in shipped])


def split_cards(text, table):
    """(head, [card]) of a TOML file of [[table]] cards. A card starts at the comment lines right above its header."""
    lines = text.split("\n")
    starts = []
    for n, line in enumerate(lines):
        if line.strip() == f"[[{table}]]":
            s = n
            while s > 0 and lines[s - 1].lstrip().startswith("#"):
                s -= 1
            starts.append(s)
    if not starts:
        return text, []
    head = "\n".join(lines[:starts[0]])
    cards = ["\n".join(lines[a:b]) for a, b in zip(starts, starts[1:] + [len(lines)])]
    return head, cards


def card_id(card, table):
    try:
        return str(tomllib.loads(card).get(table, [{}])[0].get("id", ""))
    except tomllib.TOMLDecodeError:
        return ""


def ids(text, table):
    try:
        return {str(c.get("id")) for c in tomllib.loads(text).get(table, [])}
    except tomllib.TOMLDecodeError:
        return set()


def joined(head, cards):
    parts = [head.rstrip("\n")] + [c.strip("\n") for c in cards]
    return "\n\n".join(p for p in parts if p) + "\n"


def merge_steps(mine, base, kit):
    """(text, done, new): the new kit's Setup cards without each card of the old kit the person has done, with each
    card of their own."""
    have, shipped = ids(mine, "step"), ids(base, "step")
    head, cards = split_cards(kit, "step")
    now = {card_id(c, "step") for c in cards}
    done = (shipped - have) & now
    own = [c for c in split_cards(mine, "step")[1] if card_id(c, "step") not in shipped | now]
    new = sorted(now - shipped - have)
    if not done and not own:
        return kit, [], new
    return joined(head, [c for c in cards if card_id(c, "step") not in done] + own), sorted(done), new


def merge_rulings(mine, base, kit):
    """(text, new): the person's decision cards as they stand, with each card the new kit added."""
    known = ids(mine, "ruling") | ids(base, "ruling")
    added = [c for c in split_cards(kit, "ruling")[1] if card_id(c, "ruling") not in known]
    if not added:
        return mine, []
    return mine.rstrip("\n") + "\n\n" + "\n\n".join(c.strip("\n") for c in added) + "\n", [card_id(c, "ruling") for c in added]


def merge_sections(mine, base, kit, headings, frame=True):
    """The new kit's text with the person's words under each heading of headings, or None when they changed more of
    the file than those, or a heading they wrote under is not in the new kit's file. With frame False, a change of
    theirs outside the headings is left out, not refused."""
    mine_frame, bodies = export_kit.section_bodies(mine, headings)
    base_frame, base_bodies = export_kit.section_bodies(base, headings)
    if frame and mine_frame != base_frame:
        return None
    lines = kit.split("\n")
    for h, body in bodies.items():
        if body == base_bodies.get(h):
            continue
        i = next((n for n, line in enumerate(lines) if line.strip() == h), None)
        if i is None:
            return None
        lines[i + 1:export_kit.section_end(lines, i)] = body.split("\n")
    return "\n".join(lines)


def carried(mine, base, kit):
    """([(key, value)], [key]): each switch value the person changed from the old kit's, where the new file has it at
    another value, and each changed switch the new file no longer has. With no old text known, every value of theirs
    the new file holds at another value is carried."""
    have = dict(controls.switches(tomllib.loads(mine)))
    shipped = dict(controls.switches(tomllib.loads(base))) if base is not None else {}
    now = dict(controls.switches(tomllib.loads(kit)))
    carry, left = [], []
    for key, value in have.items():
        if key in shipped and controls.same(shipped[key], value):
            continue
        if key not in now:
            left.append(key)
        elif not controls.same(now[key], value):
            carry.append((key, value))
    return carry, left


class Plan:
    """What an update does, worked out before its first write."""

    def __init__(self):
        self.copy = []        # files of the old folder that come over as they are
        self.write = {}       # files the update writes, with their text
        self.save = []        # the new kit's copies kept aside in dist/kit_update/<day>/
        self.kept = []        # files the person and the new kit both changed, kept as the person's
        self.records = []     # records the new kit ships a new copy of, kept as the person's
        self.aside = []       # engine files both changed: the new kit's copy runs, theirs goes to the kept folder
        self.aside_merged = []  # files of sections both changed: the new lines with their words, theirs in the folder
        self.gone = []        # engine files they changed that the new kit no longer has: theirs goes to the folder
        self.both = {}        # files both changed in other lines, with their merge by lines (by_lines)
        self.folder = KEPT    # the kept folder of this move (kept_folder)
        self.carry, self.left, self.refused = [], [], []
        self.lines = []


def whole(rel, mine, kit, base, engine=None):
    """What comes of one file, by its whole text: (theirs, why) where theirs is True when the old folder's copy comes
    over, and why is kept, records, aside or None for the line that names it. An engine file (is_engine, unless engine
    says) that both changed, or that the person changed and the new kit no longer has, is as the new kit has it, and
    aside sends the person's copy to the kept folder."""
    if rel == TRACKER:
        return True, None
    record = is_record(rel)
    engine = is_engine(rel) if engine is None else engine and not record
    changed = not base.has(rel) or not base.same(rel, mine)
    if record and not base.exact:   # by a first commit a record is always theirs, named when the new kit has another copy
        return True, (None if kit is None or kit == mine or base.same(rel, kit) else "records")
    if kit is None:
        if changed and base.has(rel) and not record:
            return (False, "aside") if engine else (True, "kept")
        return record or changed, None
    if kit == mine or not changed:
        return False, None
    if base.has(rel) and base.same(rel, kit):
        return True, None
    if record:
        return True, "records"
    return (False, "aside") if engine else (True, "kept")


def merged(p, rel, mine, kit, shipped, sections, boards):
    """The merge of one file the person changed, as text, or None when it is taken whole. The switches are no text:
    their values are carried after the copies, so it returns the new kit's own."""
    if rel == CONTROLS:
        p.carry, p.left = carried(mine, shipped, kit)
        return kit
    if shipped is None:
        return None
    if rel == SETUP:
        text, done, new = merge_steps(mine, shipped, kit)
        p.lines.append(f"Setup cards: {len(done)} you did stay done, and {len(new)} new: {', '.join(new) or 'none'}.")
        return text
    if rel == EYES:
        text, new = merge_rulings(mine, shipped, kit)
        if new:
            p.lines.append(f"Decision cards: yours as they stand, and {len(new)} new: {', '.join(new)}.")
        return text
    if rel in sections:
        text = merge_sections(mine, shipped, kit, sections[rel])
        if text is None and kit != shipped:   # both changed it outside the headings: the new lines, with their words
            text = merge_sections(mine, shipped, kit, sections[rel], frame=False)
            if text is not None:
                (p.aside_merged if text != kit else p.aside).append(rel)
        return text
    text, gone, added = merge_board(mine, shipped, kit)
    boards[0] += gone
    boards[1] += added
    return text


def plan(old, base, new=ROOT):
    """The Plan of moving old into new. Reads both folders and writes nothing."""
    p = Plan()
    sections = export_kit.kit_headings(export_kit.load_toml(new / "kit" / "export.toml"))
    boards = [0, 0]
    olds = files_of(old)
    first = first_commit_base(old) if base.exact else base   # the file as it shipped, when the manifest holds no text of it
    for rel in olds:
        if rel in NEW_ALWAYS:
            continue
        mine, kit = read(old / rel), read(new / rel)
        changed = not base.has(rel) or not base.same(rel, mine)
        if changed and kit is not None and (rel in (CONTROLS, SETUP, EYES) or rel in sections or fnmatch.fnmatchcase(rel, BOARDS)):
            kit_text = kit.decode("utf-8")
            text = merged(p, rel, mine.decode("utf-8"), kit_text, base.text(rel), sections, boards)
            if text is not None:
                if text != kit_text:
                    p.write[rel] = text
                continue
        # the made lines an older setup wrote in run_job.py are no change of theirs: their days move to the timers file
        mine = without_made(mine) if rel == RUN_JOB else mine
        theirs, why = whole(rel, mine, kit, base, engine=is_engine(rel) and rel not in sections)
        # both changed it: a merge by lines keeps both changes. A record only by a manifest, since a first commit holds
        # what setup wrote before it too (improvement i26)
        if kit is not None and (why == "aside" or why == "records" and base.exact):
            text = by_lines(rel, mine, as_shipped(rel, base, first), kit)
            if text is not None:
                p.both[rel] = text
                continue
        _take(p, rel, theirs, why, kit)
    p.folder = kept_folder(olds)
    if boards != [0, 0]:
        p.lines.append(f"Companies to watch: the {boards[0]} you took off stay off, and the {boards[1]} you added stay.")
    days, every = timer_days(_text(old / RUN_JOB), set(jobs_of(_text(new / RUN_JOB))))
    current = p.both[TIMERS].decode("utf-8") if TIMERS in p.both else _text((old if TIMERS in p.copy else new) / TIMERS) or ""
    if days:
        try:   # a file of theirs that does not read, or reads in a form a [made] line cannot join, keeps its text
            text = with_timers(current, days, every)
            tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            text = current
            p.lines.append(f"Press timer: your older kit says it was made on {days.get(PICKUP) or min(days.values())}, "
                           f"but that day could not be written in {TIMERS}, so it is not in it.")
        if text != current:
            p.write[TIMERS] = text
    # the switch says the time the timer runs on, set again with the person's values and counted as none of their changes
    time, line = timer_switch(p.write.get(TIMERS, current), _text(old / CONTROLS), base.text(CONTROLS), _text(new / CONTROLS))
    p.carry += [(EVERY_KEY, time)] if time else []
    p.lines += [line] if line else []
    for rel, text in p.write.items():
        if rel.endswith(".toml"):
            tomllib.loads(text)  # a merge that would not parse stops here, before any write
    return p


def _take(p, rel, theirs, why, kit):
    if why == "aside":
        (p.aside if kit is not None else p.gone).append(rel)
        return
    if not theirs:
        return
    p.copy.append(rel)
    if why and kit is not None:
        p.save.append(rel)
    if why == "kept":
        p.kept.append(rel)
    elif why == "records":
        p.records.append(rel)


def refuse_unless_ready(old, new=ROOT):
    """Stop before any write when the two folders are not a new kit and an older one that was set up."""
    old = old.resolve()
    if not (new / export_kit.MANIFEST_FILE).is_file():
        raise Refused(f"This folder has no {export_kit.MANIFEST_FILE}, so it is no new kit an update can fill. Nothing was written.")
    if owner_name(new) or (new / ".git").exists():
        raise Refused("This folder is set up already: it holds a name or a record of changes, so an update would write over "
                      "it. Unzip the new kit into a new folder and run it there. Nothing was written.")
    if old == new or new in old.parents or old in new.parents:
        raise Refused(f"{old} is this folder or holds it, or sits inside it. Name the folder of the older kit. Nothing was written.")
    if not (old / "kit" / "README.md").is_file() or not (old / ME).is_file() or not (old / "scripts" / "tracker.py").is_file():
        raise Refused(f"{old} holds no kit: it has no kit/README.md, config/me.toml or scripts/tracker.py. Nothing was written.")
    if not owner_name(old):
        raise Refused(f"The kit in {old} was never set up: its config/me.toml holds no name, so there is nothing to move. "
                      "Setup starts here as new. Nothing was written.")
    if (old / ".git").exists() and not (old / ".git").is_dir():
        raise Refused(f"The record of changes in {old} is a link to another folder, so it cannot come over whole. Nothing was written.")
    if (old / ".git").is_dir() and not shutil.which("git"):
        raise Refused("git is not found on this computer, and the old kit's record of changes needs it. Nothing was written.")
    was, now = made_of(old), made_of(new)
    if was and now and was > now:
        raise Refused(f"The kit in {old} was made on {was}, after this one ({now}): use the newer one. Nothing was written.")
    base = manifest_base(old) or first_commit_base(old)
    if base is None:
        raise Refused(f"{old} holds no kit manifest and no first commit, so nothing tells your changes from the kit's. "
                      "Nothing was written.")
    return old, base


def refused_why(key, line):
    """Why the new kit's switches refused a value the move carried, in plain words, from the line controls.py set gave
    (controls.refused_for). A line of another form, such as one for a switch the new kit's file writes on two lines,
    says only a hand edit changes it."""
    what, detail = controls.refused_for(key, line)
    if what == "limits":
        return f"the new kit takes a number from {detail[0]} to {detail[1]} there"
    if what == "choices":
        names = list(detail)
        return f"the new kit takes only {', '.join(names[:-1]) + ' or ' if len(names) > 1 else ''}{names[-1]} there"
    if what == "keep":
        return "the new kit keeps at least one line in that list"
    if what == "pattern":
        return f'Claude cannot read its line "{detail}" as words to look for'
    if what == "kind":
        return "the new kit takes another kind of value there"
    return "its line in the new kit's file changes only by hand"


def carry_switches(p, new):
    """Set each carried value again in the switches file of new, by the code controls.py set runs, counting none. Each
    value it refuses goes to p.refused with the reason, in plain words (refused_why)."""
    was = os.environ.get("JOB_CONTROLS")
    os.environ["JOB_CONTROLS"] = str(new / CONTROLS)   # this folder's file, whatever controls.py names by default
    controls._load.cache_clear()
    try:
        for key, value in p.carry:
            try:
                controls.set_value(key, controls.text_of(value))
            except controls.ControlsError as e:
                p.refused.append((key, refused_why(key, str(e.code))))
    finally:
        if was is None:
            os.environ.pop("JOB_CONTROLS", None)
        else:
            os.environ["JOB_CONTROLS"] = was
        controls._load.cache_clear()


def migrate(new):
    r = subprocess.run([sys.executable, str(new / "scripts" / "tracker.py"), "migrate"], cwd=new, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=clean_env())
    if r.returncode:
        raise Refused(f"The tracker came over, but adding the new kit's columns failed: {(r.stderr or r.stdout).strip()[:300]}")
    said = r.stdout.strip()
    return "Tracker: its columns were the new kit's already." if said in ("", "nothing to add") else \
        "Tracker: " + ". ".join(said.splitlines()) + "."


def changed_paths(old, new):
    """(changed, gone): the files of new that differ from old or are new, and the files of old that new has no more."""
    olds, news = set(files_of(old)), set(files_of(new))
    changed = sorted(r for r in news if r not in olds or not filecmp.cmp(old / r, new / r, shallow=False))
    return changed, sorted(olds - news)


def hidden_of(new):
    """What the ignore files of new hide that is not on record, a folder ending in /: git add takes none of it. Read
    whole, with no names given, since git check-ignore refuses names read as plain names (tidy lane of T27 session 5)."""
    out = git(new, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory").stdout
    return [r for r in out.decode("utf-8", "surrogateescape").split("\0") if r]


def commit(new, day, changed, gone, kept=KEPT):
    """Commit each changed file and each file that left, by path, as Kit updated to <day>. Returns its line. A file the
    ignore files hide stays off the record, except a copy in the kept folder, which goes on it all the same, since the
    move's report says the record holds every kept copy (tidy lane of T27 session 5)."""
    tracked = set(git(new, "ls-files", "-z").stdout.decode("utf-8", "surrogateescape").split("\0")) - {""}
    paths = changed + [r for r in gone if r in tracked]
    hidden = hidden_of(new) if paths else []
    hid = {r for r in paths if any(r == h or (h.endswith("/") and r.startswith(h)) for h in hidden)}
    forced = [r for r in paths if r in hid and r.startswith(kept + "/")]
    paths = [r for r in paths if r not in hid or r in forced]
    if not paths:
        return "Nothing changed for the record of changes."
    message = f"Kit updated to {day}"
    for args, part in ((("add", "-A"), [r for r in paths if r not in forced]), (("add", "-f"), forced),
                       (("commit", "-q", "-m", message), paths)):
        r = git(new, *args, "--pathspec-from-file=-", "--pathspec-file-nul",
                data="\0".join(part).encode("utf-8", "surrogateescape") + b"\0") if part else None
        if r is not None and r.returncode:
            said = (r.stderr or r.stdout).decode("utf-8", "replace").strip()
            raise Refused(f"Everything came over, but the commit failed: {said[:300]}")
    return f"Committed as {message}, {len(paths)} files."


def made_line(new):
    """The line on the press timer, read from config/timers.toml once every file is written: the day it was made, one
    line that names a file whose days do not read, or "" when it holds no day for the timer. Nothing it reads stops the
    move (H1 of T27 session 5). Such a file is the older kit's as it was, since a day the move adds is written only into
    a file that reads, and only when it reads after (plan)."""
    try:
        made = tomllib.loads((new / TIMERS).read_text(encoding="utf-8")).get("made", {})
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        made = None
    day = made.get(PICKUP) if isinstance(made, dict) else ""
    day = day.isoformat() if isinstance(day, dt.date) and not isinstance(day, dt.datetime) else day
    if not isinstance(made, dict) or (day is not None and not is_day(day)):
        return (f"Press timer: the days in {TIMERS} do not read, so this kit knows no day the timer was made. "
                "The file came over from your older kit as it was, so ask Claude to mend it.")
    return f"Press timer: made on {day}. It runs in the folder it was made in, so check it runs in this one." if day else ""


def run(old_arg, new=ROOT):
    old, base = refuse_unless_ready(Path(old_arg).expanduser(), new)
    day = made_of(new) or dt.date.today().isoformat()
    try:
        p = plan(old, base, new)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise Refused(f"A file of {old} could not be read for the merge: {e}. Nothing was written.")
    step = "copying the files"
    try:
        saved = new / SAVED / day
        for rel in p.save:
            (saved / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(new / rel, saved / rel)
        for rel in p.copy:
            (new / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old / rel, new / rel)
        for rel, data in p.both.items():
            (new / rel).write_bytes(data)
        for rel, text in p.write.items():   # after the merges by lines, so a day the timers file takes wins
            (new / rel).write_text(text, encoding="utf-8")
        for rel in p.aside + p.aside_merged + p.gone:
            (new / p.folder / kept_as(rel)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old / rel, new / p.folder / kept_as(rel))
        step = "setting the switches"
        carry_switches(p, new)
        step = "copying the record of changes"
        if (old / ".git").is_dir():
            shutil.copytree(old / ".git", new / ".git", symlinks=True)
        step = "adding the tracker's columns"
        tracker = migrate(new)
        step = "committing"
        done = commit(new, day, *changed_paths(old, new), kept=p.folder) if (new / ".git").is_dir() else \
            "No record of changes came over, so nothing was committed."
    except Refused as e:
        raise Refused(f"{e.line} The update stopped while {step}. The old folder is as it was: unzip the new kit again into "
                      "a new folder and run the update there.")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise Refused(f"The update stopped while {step}: {e}. The old folder is as it was: unzip the new kit again into a "
                      "new folder and run the update there.")
    lines = [f"Moved into this kit from {old}, read by {base.how}: your profile, settings, applications and record of changes."]
    lines.append(f"Switches: {len(p.carry) - len(p.refused)} of yours set again." + (
        f" Left with the new kit: {', '.join(p.left)}." if p.left else ""))
    lines += [f"Not carried: your value of {key}, since {why}." for key, why in p.refused]
    lines += p.lines
    if p.both:
        lines.append(f"Your changes and the new kit's are both in these files, since you each changed other lines: "
                     f"{', '.join(p.both)}.")
    if p.kept:
        lines.append(f"Kept as yours, since you changed them and so did the new kit: {', '.join(p.kept)}."
                     + (f" The new kit's copies are in {SAVED}/{day}." if set(p.kept) & set(p.save) else ""))
    if p.records:
        lines.append(f"Your own files the new kit ships a new copy of, kept as yours: {', '.join(p.records)}. "
                     f"Its copies are in {SAVED}/{day}.")
    if p.aside:
        lines.append(f"Your own changes are in the folder {p.folder}, since the new kit changed these files too and its "
                     f"copies run now: {', '.join(map(kept_as, p.aside))}.")
    if p.aside_merged:
        lines.append(f"Your words under the headings of these files came into the new kit's copies, and your whole files "
                     f"are in the folder {p.folder}: {', '.join(map(kept_as, p.aside_merged))}.")
    if p.gone:
        lines.append(f"The new kit has these files no more, so yours are in the folder {p.folder}: {', '.join(map(kept_as, p.gone))}.")
    if any(map(app_loads, p.aside + p.aside_merged + p.gone)):
        lines.append(f"In the folder {p.folder}, a copy the Claude app could load ends in .txt, so only the new kit's copy runs.")
    if any(map(git_reads, p.aside + p.aside_merged + p.gone)):
        lines.append(f"In the folder {p.folder}, a copy of .gitignore or .gitattributes ends in .txt, so the record of changes "
                     "takes no rule from it and keeps every copy there.")
    lines.append(tracker)
    timer = made_line(new)
    lines += [timer] if timer else []
    lines.append(done)
    lines.append("One step left: build the page and publish it to the same link, config/me.toml under [page] url, "
                 "naming no capabilities, so the page keeps the four it has.")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="Move the records of an older kit into this newer one")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("from")
    f.add_argument("old")
    a = ap.parse_args(argv)
    for k in [k for k in os.environ if k.startswith(REDIRECTS)]:
        del os.environ[k]   # the switches set again are this folder's, whatever a session pointed controls.py at
    try:
        lines = run(a.old)
    except Refused as e:
        print(e.line, file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
