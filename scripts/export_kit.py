#!/usr/bin/env python3
"""Starter kit export: a fresh copy of this job search system that a new person can install.

Usage
  python3 scripts/export_kit.py build <out dir> [--zip]   write the kit into <out dir>, a new or empty folder
  python3 scripts/export_kit.py build <out dir> --zip --replace
                                                          make the kit again over the last one (Make a kit)
  python3 scripts/export_kit.py check <dir>               list every private word left in a folder's text files

What goes in. Only the engine paths in ENGINE below: the scripts, the control page template, the
commands /apply, /interview and /replies, the two skills, the reviewer agent, the judge panel
workflow, the config files, the CV and letter class files, and the tests in TESTS. Nothing else is
read. DENY names what never goes in, even when a pattern above would match it: CV and letter
outputs, documents, network, profile content, retro, training, studio, archive, logs, tasks, the
tracker and the owner's own config. There is no git history in the kit.

What changes on the way. Personal files are replaced with the templates in kit/templates, which
mirror the kit's own layout (kit/templates/config/me.toml becomes config/me.toml). kit/README.md,
kit/CLAUDE.md, kit/starter-prompt.md and kit/commands/*.md go to the top and to .claude/commands.
Templates with no engine copy are the kit's own: the start step (.claude/hooks/start.sh, run by the
SessionStart hook in .claude/settings.json), scripts/install_tools.sh and scripts/install_tools.py, which install
Python and TeX on macOS, Linux and Windows without an admin password, scripts/kit_path.sh, which puts them first
on PATH, the CV analysis setup shows first (10-cv-analysis.md, checked by scripts/cv_analysis.py), and
.gitattributes, which keeps every text file's line ends LF on Windows too (Git for Windows writes CRLF into each
file an undo touches without it, 9 Nov).
Every engine file then passes through transform():
  1. Sections named in kit/export.toml [[section]] get a new body (an answer bank becomes a blank one).
     The tests drop_tests names leave their file, since they pin the owner's own switches and timers,
     and a line that fits a pattern of drop_lines leaves its file (the day the owner made a timer).
  2. The owner's exact swaps in config/me.toml [kit] replace, then the kit's own in kit/export.toml,
     and the TOML tables kit/export.toml drop_tables names are removed.
  3. In prose (.md and .toml), a dated ruling in brackets that names him or his word is removed,
     and a line that opens on "His words" is dropped.
  4. His name becomes "the candidate" ("Your Name" in LaTeX), and in prose, prompts and page text
     (.md, .toml, .js, .html) he, his, him and himself become the candidate, the candidate's and
     themselves, by the word-boundary table PRONOUNS. Python keeps its words, since some are patterns.
     In .js and .html the possessive takes a curly apostrophe, so a quoted string stays one string,
     and an anchored regex literal such as /^his words/ keeps its words, since Python writes that data.
     In markdown, "the candidate" that opens a line, a cell or a sentence gets its capital.
  5. A line of markdown or LaTeX, or a comment line of TOML, that still holds a private word is
     dropped. Anywhere else the word becomes "candidate", so the file still parses and runs. Each is
     listed in the build's report.
kit/ itself is copied as it is, so the new owner can export a kit of their own. The files a Mac or Windows
leaves in a folder by itself (.DS_Store, Thumbs.db, desktop.ini) never go in.
config/controls.toml is reset: the mailbox, places, titles and fit words are blanked, every timed
job is off, and a [values] section holds the values rulings that /setup asks. The tracker is a new
workbook with the real one's sheets, header rows, lists and dashboard, and no row. Its CV preset list
is the kit template's, HOME and REMOTE, since scripts/tracker.py reads the presets from config/me.toml.

The private words are the owner's: [owner] name, email, website, phones and linkedin, [page] url
and [kit] private in config/me.toml. A word counts wherever letters and digits do not run on into it,
so ada_resume.js and ada-cv hold the word ada. build ends with check() over every text file and every cell
of the new workbook, and stops with the list when any word is left. So this file holds no one's
name and ships in the kit, and a new owner can export their own.

--zip also writes <out dir>.zip. Nothing outside <out dir> and that zip is written.

--replace makes the kit again over a kit made before, as the press Make a kit on the control page does each time.
The new kit is built beside the old one, in .<name>.new, and takes its place, with its zip, only once it passes.
So a build that stops leaves the last kit and its zip whole. A folder that holds files but no kit/README.md is no
kit, and is refused.
"""
import argparse
import fnmatch
import re
import shutil
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "kit"
TEMPLATES = KIT / "templates"
ME = ROOT / "config" / "me.toml"
EXPORT = KIT / "export.toml"
TRACKER = ROOT / "job_search_tracker.xlsx"

# The engine, as paths relative to the repo. A pattern with * matches inside one folder only.
ENGINE = [
    "LICENSE",
    "scripts/*.py",
    "scripts/control_page.html",
    ".claude/commands/apply.md",
    ".claude/commands/interview.md",
    ".claude/commands/replies.md",
    ".claude/agents/reviewer.md",
    ".claude/workflows/judge-panel.js",
    ".claude/skills/job-application-assistant/SKILL.md",
    ".claude/skills/job-application-assistant/03-writing-style.md",
    ".claude/skills/job-application-assistant/05-cv-templates.md",
    ".claude/skills/job-application-assistant/06-cover-letter-templates.md",
    ".claude/skills/job-application-assistant/08-submit.md",
    ".claude/skills/job-application-assistant/09-voice.md",
    ".claude/skills/job-scraper/SKILL.md",
    "config/actions.toml",
    "config/parts.toml",
    "config/controls.toml",
    "config/boards/*.txt",
    "cover_letters/cover.cls",
    "cover_letters/OpenFonts/fonts/*/*",
]
# Tests that hold on an empty profile. The others pin the owner's canon, tracker, cards or switch
# values, so they stay home. kit/templates/tests/test_kit.py checks the kit as installed.
TESTS = [
    "tests/__init__.py",
    "tests/test_run_job.py",
    "tests/test_portable.py",
]
# Never in the kit, whatever ENGINE says. Checked on every path written.
DENY = [
    ".git", ".git/*", ".worktrees/*", "archive/*", "retro/*", "training/*", "studio/*", "logs/*", "tasks/*",
    "documents/applications/*", "documents/interviews/*", "documents/meetings/*", "documents/panels/*",
    "network/*.md", "profile/stories.md", "profile/history.md", "profile/claims.toml", "profile/presence.toml",
    "profile/rules.md", "profile/sessions_pass.md", "profile/own_words.md", "profile/open_facts.toml",
    "cv/main_*.pdf", "cv/lenses/*", "cover_letters/cover_*", "cover_letters/outreach_*", "cover_letters/email_*",
    "job_scraper/*", "*.xlsx.lock", "config/map_handled.json", ".claude/settings.local.json",
    "tests/test_export_kit.py",
    # the owner's own probe of the Claude app and the bundle that installs it: no kit part, command or card uses them
    "scripts/host_probe.py", "scripts/probe_bundle.py", "tests/test_host_probe.py", "tests/probe_host_harness.mjs",
    "tests/mcpb-manifest-v0.3.schema.json", "tools/probe-bundle/*",
]
# Files a Mac or Windows writes in a folder by itself. They never go in the kit.
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
# Files whose engine copy is personal. The template must exist, or build stops.
MUST_TEMPLATE = [
    "CLAUDE.md", "README.md",
    ".claude/skills/job-application-assistant/01-candidate-profile.md",
    ".claude/skills/job-application-assistant/02-behavioral-profile.md",
    ".claude/skills/job-application-assistant/04-job-evaluation.md",
    ".claude/skills/job-application-assistant/07-interview-prep.md",
    ".claude/skills/job-scraper/search-queries.md",
    "profile/README.md", "profile/own_words.md", "profile/page_changes.toml",
    "config/me.toml", "config/eyes.toml", "config/improvements.toml", "config/told.toml",
    "config/part_changes.toml", "config/setup.toml", "cv/main_example.tex", ".claude/settings.json",
    ".claude/hooks/start.sh", "scripts/install_tools.sh", "scripts/install_tools.py", "scripts/kit_path.sh",
    "scripts/cv_analysis.py", ".gitattributes",
    ".claude/skills/job-application-assistant/10-cv-analysis.md",
]
TOP = {"README.md": "README.md", "CLAUDE.md": "CLAUDE.md", "starter-prompt.md": "starter-prompt.md"}
TEXT = {".md", ".py", ".js", ".mjs", ".html", ".toml", ".json", ".txt", ".tex", ".cls", ".lens", ".sh", ".gitignore", ".gitkeep", ""}
PROSE = {".md", ".toml"}
PAGE = {".js", ".html"}  # prompts and page text: pronouns only sit in strings there. Python keeps its words, since some are patterns.
LATEX = {".tex", ".cls"}
CODE_TOKEN = "candidate"
# he, his, him and himself in prose, by word boundary. A path such as his_words is not a word here.
PRONOUNS = [
    (r"\bhimself\b", "themselves"), (r"\bHimself\b", "Themselves"),
    (r"\bhe's\b", "the candidate is"), (r"\bHe's\b", "The candidate is"),
    (r"\bhis\b", "the candidate's"), (r"\bHis\b", "The candidate's"),
    (r"\bhim\b", "the candidate"), (r"\bHim\b", "The candidate"),
    (r"\bhe\b", "the candidate"), (r"\bHe\b", "The candidate"),
]
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATE = re.compile(rf"\d{{4}}-\d{{2}}-\d{{2}}|\b\d{{1,2}} {MONTH}(?=\W|$)|\b{MONTH} \d{{1,2}}\b")
WHO = r"\bhis\b|\bhe\b|\bHis\b|\bHe\b|\byour (?:yes|word|words|call|pick|picks)\b|\bcard [a-z]\d+\b|\bconfirmed by\b"
PAREN = re.compile(r" ?\((?:[^()\n]|\([^()\n]*\))*\)")
HIS_WORDS_LINE = re.compile(r"^\s*(?:His|Their) (?:words?|call|answer)\b[^\n]*\d[^\n]*$", re.M)


def load_toml(path):
    try:
        return tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


class Owner:
    """The owner's private words and swaps, from config/me.toml."""

    def __init__(self, me):
        owner, page, kit = me.get("owner", {}), me.get("page", {}), me.get("kit", {})
        self.name = owner.get("name", "").strip()
        self.first = owner.get("first_name", "").strip() or (self.name.split()[0] if self.name else "")
        self.last = self.name.split()[-1] if len(self.name.split()) > 1 else ""
        self.replace = [tuple(p) for p in kit.get("replace", [])]
        words = [self.name, self.first, self.last, owner.get("email", ""), owner.get("website", ""),
                 owner.get("linkedin", ""), page.get("url", ""), *owner.get("phones", []), *kit.get("private", []),
                 *kit.get("private_case", [])]
        self.words = sorted({w.strip() for w in words if w and w.strip()}, key=len, reverse=True)
        self.case = set(kit.get("private_case", []))

    def pattern(self, word):
        """The word, unless a letter or digit runs on into it. An underscore is a break, so a file
        name such as ada_resume_engine.js holds the word ada."""
        flags = 0 if word in self.case else re.I
        return re.compile(r"(?<![^\W_])" + re.escape(word) + r"(?![^\W_])", flags)

    def found(self, text):
        return [w for w in self.words if self.pattern(w).search(text)]

    def names(self, text, latex=False):
        """His name in the candidate's words: possessive first, then the full name, then each part."""
        swaps = []
        for name, plain in ((self.name, "Your Name"), (self.first, "Your"), (self.last, "Name")):
            if name:
                swaps.append((name, plain if latex else "the candidate"))
        for name, new in swaps:
            if not latex:
                text = re.sub(r"(?<![\w])" + re.escape(name) + r"'s(?![\w])", "the candidate's", text)
            text = re.sub(r"(?<![\w])" + re.escape(name) + r"(?![\w])", new, text)
        return text


def matches(rel, patterns):
    return any(fnmatch.fnmatchcase(rel, p) or rel == p.rstrip("/*") for p in patterns)


def denied(rel):
    """True for a path that never goes in the kit. An empty folder's .gitkeep is always allowed."""
    return Path(rel).name != ".gitkeep" and matches(rel, DENY)


def engine_files(root=ROOT):
    """Every repo file the allowlist names, as relative paths, sorted."""
    out = set()
    for pattern in ENGINE + TESTS:
        for p in root.glob(pattern):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                if fnmatch.fnmatchcase(rel, pattern) and not denied(rel) and "__pycache__" not in rel and p.name not in JUNK:
                    out.add(rel)
    return sorted(out)


def template_files():
    """{kit path: source} for every template and top file of kit/."""
    out = {}
    for p in sorted(TEMPLATES.rglob("*")):
        # a test run inside kit/templates leaves __pycache__, which is no template
        if p.is_file() and p.name not in JUNK and "__pycache__" not in p.parts and p.suffix != ".pyc":
            out[p.relative_to(TEMPLATES).as_posix()] = p
    for src, dest in TOP.items():
        if (KIT / src).exists():
            out[dest] = KIT / src
    for p in sorted((KIT / "commands").glob("*.md")):
        out[f".claude/commands/{p.name}"] = p
    return out


def blank_sections(text, sections):
    """Give each named heading a new body, up to the next heading of the same or a higher level.
    A section names its heading exactly (heading) or by a pattern of the whole line (heading_re).
    keep = true renames the heading and keeps its body."""
    for s in sections:
        lines = text.split("\n")
        hit = (lambda l: re.fullmatch(s["heading_re"], l.strip())) if "heading_re" in s else (lambda l: l.strip() == s["heading"])
        try:
            i = next(n for n, l in enumerate(lines) if hit(l))
        except StopIteration:
            continue
        heading = lines[i].strip()
        level = len(heading) - len(heading.lstrip("#"))
        new = s.get("new_heading", heading)
        if s.get("keep"):
            lines[i] = new
            text = "\n".join(lines)
            continue
        j, fence = i + 1, False
        while j < len(lines):
            if lines[j].lstrip().startswith("```"):
                fence = not fence
            m = None if fence else re.match(r"^(#+) ", lines[j])
            if m and len(m.group(1)) <= level:
                break
            j += 1
        body = (TEMPLATES.parent / s["body"]).read_text(encoding="utf-8").rstrip("\n") if "body" in s else s.get("text", "")
        lines[i:j] = [new, "", body, ""]
        text = "\n".join(lines)
    return text


def drop_test(text, name):
    """Remove the test method name, with any decorator right above it, up to the next line at its indent or less."""
    lines = text.split("\n")
    i = next((n for n, l in enumerate(lines) if re.match(rf"\s*def {re.escape(name)}\(", l)), None)
    if i is None:
        return text
    indent = len(lines[i]) - len(lines[i].lstrip())
    start = i
    while start > 0 and lines[start - 1].strip().startswith("@") and len(lines[start - 1]) - len(lines[start - 1].lstrip()) == indent:
        start -= 1
    j = i + 1
    while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > indent):
        j += 1
    del lines[start:j]
    return "\n".join(lines)


def drop_table(text, table, ident):
    """Remove the [[table]] block whose id is ident, up to the next [[ header."""
    blocks = re.split(r"(?m)^(?=\[\[)", text)
    head = f"[[{table}]]"
    keep = [b for b in blocks if not (b.startswith(head) and re.search(rf'(?m)^id = "{re.escape(ident)}"', b))]
    return "".join(keep)


def capitals(text):
    """The candidate at the start of a line, a heading, a list item, a table cell or a sentence."""
    return re.sub(r"(^[ \t]*(?:#+ |[-*>] |\d+\. |\| )?(?:\*\*)?|[.!?:]\s+(?:\*\*)?|\| )the candidate",
                  lambda m: m.group(1) + "The candidate", text, flags=re.M)


def strip_rulings(text, owner):
    """Remove dated rulings in brackets that name him, and lines that open on his words."""
    who = re.compile(WHO + (r"|(?<![\w])" + re.escape(owner.first) + r"(?![\w])" if owner.first else ""))

    def cut(m):
        inner = m.group(0)
        return "" if DATE.search(inner) and who.search(inner) else inner

    text = PAREN.sub(cut, text)
    return HIS_WORDS_LINE.sub("", text)


# An anchored regex literal in page code, such as /^his words/i. Its words are data Python writes, so they stay.
REGEX_LITERAL = re.compile(r"(?<![\w)\]])/\^(?:\\.|[^/\\\n])+/[dgimsuy]*")


def neutral(text, code=False):
    """he, his and him in the candidate's words. code is for .js and .html: the possessive takes a curly
    apostrophe, so 'his LinkedIn' stays one quoted string, and anchored regex literals keep their words."""
    kept = []
    if code:
        def hold(m):
            kept.append(m.group(0))
            return f"\x00{len(kept) - 1}\x00"
        text = REGEX_LITERAL.sub(hold, text)
    for rx, new in PRONOUNS:
        text = re.sub(rx, new.replace("'", "\u2019") if code else new, text)
    if code:
        text = re.sub("\x00(\\d+)\x00", lambda m: kept[int(m.group(1))], text)
    return text


def transform(rel, text, owner, rules, report):
    """One engine file's text as the kit holds it. report gets a line for each line dropped or word redacted."""
    suffix = Path(rel).suffix
    prose, latex = suffix in PROSE, suffix in LATEX
    text = blank_sections(text, [s for s in rules.get("section", []) if s["file"] == rel])
    for d in rules.get("drop_tests", []):
        if d["file"] == rel:
            text = drop_test(text, d["test"])
    for d in rules.get("drop_lines", []):
        if d["file"] == rel:
            text = "\n".join(line for line in text.split("\n") if not re.fullmatch(d["pattern"], line))
    for old, new in owner.replace + [tuple(p) for p in rules.get("replace", [])]:
        text = text.replace(old, new)
    for d in rules.get("drop_tables", []):
        if d["file"] == rel:
            text = drop_table(text, d["table"], d["id"])
    if prose:
        text = strip_rulings(text, owner)
    text = owner.names(text, latex=latex)
    if prose or suffix in PAGE:
        text = neutral(text, code=suffix in PAGE)
    if suffix == ".md":
        text = capitals(text)
    kept = []
    for line in text.split("\n"):
        left = owner.found(line)
        if not left:
            kept.append(line)
        elif suffix == ".md" or latex or prose and line.lstrip().startswith("#"):
            report.append(f"{rel}: dropped a line naming {', '.join(left)}: {line.strip()[:90]}")
        else:
            for w in left:
                line = owner.pattern(w).sub(CODE_TOKEN, line)
            report.append(f"{rel}: redacted {', '.join(left)} in code")
            kept.append(line)
    return "\n".join(kept)


def toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def reset_controls(text, rules):
    """The switches with the owner's values reset, every timed job off, and the values section added. The owner's own
    [values] rulings stay home: the kit's template takes their place, so a new owner starts from its defaults."""
    resets = rules.get("controls", {}).get("reset", {})
    header = re.compile(r"^\[([A-Za-z0-9_.]+)\]\s*(#.*)?$")
    key = re.compile(r"^([A-Za-z0-9_]+)\s*=")
    values = TEMPLATES / "controls_values.toml"
    section, out = "", []
    for line in text.split("\n"):
        h = header.match(line)
        if h:
            section = h.group(1)
        if values.exists() and (section == "values" or section.startswith("values.")):
            continue
        k = key.match(line)
        if k:
            full = f"{section}.{k.group(1)}"
            if full in resets:
                line = f"{k.group(1)} = {toml_value(resets[full])}"
            elif section.startswith("schedule.") and k.group(1) == "enabled":
                line = "enabled = false"
        out.append(line)
    text = "\n".join(out).rstrip("\n") + "\n"
    if values.exists():
        text += "\n" + values.read_text(encoding="utf-8")
    tomllib.loads(text)
    return text


def setup_cards(text):
    """The first-run cards, without a timer card whose job the exported run_job.py does not have."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import run_job
        jobs = set(run_job.JOBS)
    finally:
        sys.path.pop(0)
    blocks = re.split(r"(?m)^(?=\[\[step\]\])", text)
    keep = [b for b in blocks if not (m := re.search(r'(?m)^job = "([^"]+)"', b)) or m.group(1) in jobs]
    return "".join(keep)


def empty_tracker(dest, source=TRACKER):
    """A new workbook with the sheets, header rows and dashboard of source, and no row of data. Its lists
    are rebuilt with the CV presets of the kit's own me.toml, so a dropdown names none of the owner's."""
    from openpyxl import load_workbook
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import tracker
    finally:
        sys.path.pop(0)
    wb = load_workbook(source)
    for ws in wb.worksheets:
        if ws.title in ("Dashboard", "Lists"):
            continue
        if ws.max_row > 1:
            ws.delete_rows(2, ws.max_row)
    tracker.build_lists(wb, tracker.cv_presets(TEMPLATES / "config" / "me.toml"))
    wb.properties.creator = "job search kit"
    wb.properties.lastModifiedBy = "job search kit"
    wb.save(dest)


def workbook_text(path):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    cells = [str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
    props = [str(v) for v in vars(wb.properties).values() if isinstance(v, str)]
    return "\n".join(cells + props)


def is_text(path):
    return path.suffix in TEXT or path.name in (".gitignore", ".gitkeep")


def check(folder, owner=None):
    """[(relative path, words)] for every text file or workbook in folder that holds a private word."""
    owner = owner or Owner(load_toml(ME))
    folder = Path(folder)
    hits = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix == ".xlsx":
            text = workbook_text(p)
        elif is_text(p):
            text = p.read_text(encoding="utf-8", errors="replace")
        else:
            continue
        left = owner.found(text)
        if left:
            hits.append((p.relative_to(folder).as_posix(), left))
    return hits


def build(out, make_zip=False, root=None):
    """Write the kit into out. Returns the report lines. Stops when out holds files or a private word is left."""
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty. Give a new or empty folder.")
    if out == ROOT or ROOT in out.parents and not str(out).startswith(str(ROOT / "dist")):
        raise SystemExit(f"{out} is inside the repo. Use dist/<name> or a folder outside it.")
    owner = Owner(load_toml(ME))
    rules = load_toml(EXPORT)
    renames = rules.get("rename", {})
    templates = template_files()
    missing = [t for t in MUST_TEMPLATE if t not in templates]
    if missing:
        raise SystemExit(f"Missing templates in kit/templates: {', '.join(missing)}")
    report = []
    out.mkdir(parents=True, exist_ok=True)
    for rel in engine_files():
        if rel in templates:
            continue
        src = ROOT / rel
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not is_text(src):
            shutil.copy2(src, dest)
            continue
        text = src.read_text(encoding="utf-8")
        for old, new in renames.items():
            text = text.replace(old, new)
        if rel == "config/controls.toml":
            text = reset_controls(text, rules)
        text = transform(rel, text, owner, rules, report)
        dest.write_text(text, encoding="utf-8")
        if src.stat().st_mode & 0o111:
            dest.chmod(dest.stat().st_mode | 0o111)
    for rel, src in templates.items():
        if rel == "controls_values.toml" or rel.startswith("sections/"):
            continue
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text(encoding="utf-8")
        if rel == "config/setup.toml":
            text = setup_cards(text)
        dest.write_text(text, encoding="utf-8")
    for src in sorted(KIT.rglob("*")):  # the kit's own sources, so the new owner can export a kit too
        if src.is_file() and src.name not in JUNK and "__pycache__" not in src.parts:
            dest = out / "kit" / src.relative_to(KIT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    empty_tracker(out / "job_search_tracker.xlsx")
    for rel in [r for r in (p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
                if denied(r) and r not in templates and not r.startswith("kit/")]:
        raise SystemExit(f"A denied path was written: {rel}")
    hits = check(out, owner)
    if hits:
        lines = "\n".join(f"  {rel}: {', '.join(w)}" for rel, w in hits)
        raise SystemExit(f"Private words are left in the kit at {out}:\n{lines}")
    if make_zip:
        report.append(f"zip: {zip_kit(out)}")
    return report


def zip_kit(out):
    """Write <out>.zip, every file of out under one folder of its name, through a temp file. Returns its path."""
    zpath = out.with_suffix(".zip") if out.suffix == "" else Path(str(out) + ".zip")
    tmp = zpath.with_name(f".{zpath.name}.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file():
                z.write(p, Path(out.name) / p.relative_to(out))
    tmp.replace(zpath)
    return zpath


def replace(out, make_zip=False):
    """build again over the kit in out: the new kit is built in .<name>.new beside it and takes its place only once
    it passes, so a build that stops leaves the last kit whole. Refuses a folder with files that holds no kit."""
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()) and not (out / "kit" / "README.md").is_file():
        raise SystemExit(f"{out} holds no kit, so it is not replaced. Give a new or empty folder.")
    new = out.with_name(f".{out.name}.new")
    shutil.rmtree(new, ignore_errors=True)
    try:
        report = build(new)
    except BaseException:
        shutil.rmtree(new, ignore_errors=True)
        raise
    shutil.rmtree(out, ignore_errors=True)
    new.rename(out)
    if make_zip:
        report.append(f"zip: {zip_kit(out)}")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Starter kit export")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out")
    b.add_argument("--zip", action="store_true")
    b.add_argument("--replace", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("folder")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        hits = check(a.folder)
        for rel, words in hits:
            print(f"{rel}: {', '.join(words)}")
        print("clean" if not hits else f"{len(hits)} files hold a private word")
        return 1 if hits else 0
    report = replace(a.out, a.zip) if a.replace else build(a.out, a.zip)
    for line in report:
        print(line)
    files = sum(1 for p in Path(a.out).rglob("*") if p.is_file())
    print(f"Kit written to {a.out}: {files} files, no private word left.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
