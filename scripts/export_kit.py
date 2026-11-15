#!/usr/bin/env python3
"""Starter kit export: a fresh copy of this job search system that a new person can install.

Usage
  python3 scripts/export_kit.py build <out dir> [--zip]   write the kit into <out dir>, a new or empty folder
  python3 scripts/export_kit.py build <out dir> --zip --replace
                                                          make the kit again over the last one (Make a kit)
  python3 scripts/export_kit.py check <dir>               list every private word left in a folder's text files

What goes in. Only the engine paths in ENGINE below: the scripts, the control page's sources in scripts/page,
the commands /apply, /interview and /replies, the two skills, the reviewer agent, the judge panel
workflow, the config files (the agents and the words of the new page among
them), the CV and letter class files, and the tests in TESTS. The new page's tests stay home, since they need
Chrome: tests/test_page_kit.py builds and opens the page inside a kit made here. Nothing else is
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
The new page's sources (VERBATIM) are copied byte for byte: its code uses the word his as a name, so the pronoun
step below would break it. The check at the end still reads them, .css too, and stops on a private word.
In every other text file the paths of kit/export.toml [rename] take their new name, by the whole path and by the
file name where it stands alone (rename), and the file then passes through transform():
  0. In TOML, a block that opens on the comment Kept home leaves, up to the next blank line or table header
     (drop_kept_home): the owner's own work outside the engine, such as the page's words for the owner's
     training, retro, probe and a folder of their home. Its names stay in the owner's file, never in kit/.
  1. Sections named in kit/export.toml [[section]] get a new body (an answer bank becomes a blank one).
     The tests drop_tests names leave their file, for a test that would pin the owner's own switches or
     timers. The list is empty since 12 Nov, when every test began to write what it needs on its own copy.
     A line that fits a pattern of drop_lines leaves its file (an unproven line only the owner's records hold).
     The day the owner made a timer is in config/timers.toml, whose template ships with no day.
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
  5. In TOML, an item of a list that is a private word, whole, leaves the list (drop_items): the owner's
     town leaves the places of the page's words, where the word candidate would read as a place.
  6. A line of markdown or LaTeX, or a comment line of TOML, that still holds a private word is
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

The front door. "Start here.html" at the top of the kit is kit/README.md made easy to read in any browser, with no
internet. start_here() renders the README into the shell kit/start_here.html. Each "## Step N of M: title" heading
becomes a step card marked data-step="N", and <main> carries data-steps="M". The count comes from the README, and the
build stops when the headings do not run 1 to M. A line that opens on **Mac:**, **Windows:** or **Linux:** shows for
that system only, and a line that is only that label marks the list under it the same way. In step 2 the words "your
home folder" are marked, so the page can write the friend's real home folder after them. In step 4 the paragraph that
opens on **The quick way.** becomes the Open in Claude box, which the page fills with a claude:// link built from its
own folder. The README stays the text twin, so the two say the same thing. The page carries the day the kit was made.

Pictures. A <template data-pic="N"> block in the shell is taken out of the shell and put into step N's card at build
time, so a picture shows with no script. It goes at the end of the card, or after the paragraph or list that starts
with the words in its data-after="..." attribute. A data-os="mac", "windows" or "linux" attribute goes onto the
picture's box, so the page shows it only for that system. The build stops when step N or those words are missing.
Pictures are SVG written inside the template, never a separate file, so the private-word check reads them with the
page. They are drawn from shapes and text only, with no path data, and coloured by the page's own colour names.

Problem reports. config/report.toml in the kit holds made, the day the kit was made, and to, the address a friend's
problem report goes to (.claude/commands/report.md, scripts/report.py). to is the owner's [kit] report_to of
config/me.toml, which is the owner's own call and is empty unless set. It is the one private word a kit may hold, and
only on that one line of that one file: check() skips exactly the line to = "<report_to>" there and reads every other
line and file as before. The file is written by build, never copied, so a friend who makes a kit of their own writes
their own address there, or none.

The manifest. config/kit_manifest.json, written last, holds made, the day the kit was made, files, the sha256 of every
file as it ships but the tracker, config/report.toml and itself (UNHASHED), and texts, the whole text of the files of
MANIFEST_TEXTS and of the sections of kit/export.toml. scripts/kit_update.py reads it in the older kit a friend set up,
so it tells the friend's own changes from the kit's when it moves their records into a newer kit (improvement i23).
The check at the end reads it with the rest, and no report address stands in it.

--zip also writes <out dir>.zip. Nothing outside <out dir> and that zip is written.

--replace makes the kit again over a kit made before, as the press Make a kit on the control page does each time.
The new kit is built beside the old one, in .<name>.new, and takes its place, with its zip, only once it passes.
So a build that stops leaves the last kit and its zip whole. A folder that holds files but no kit/README.md is no
kit, and is refused.
"""
import argparse
import datetime as dt
import hashlib
import html
import fnmatch
import json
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
    "scripts/page/*",  # the new page's 20 sources, copied as they are (VERBATIM). The old page's copy is in archive/, which is denied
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
    "config/agents.toml",
    "config/page_words.toml",
    "config/usage_facts.toml",  # the dated facts the lines on what a run uses come from. The owner's measures stay home
    "config/boards/*.txt",
    "cover_letters/cover.cls",
    "cover_letters/OpenFonts/fonts/*/*",
]
# Tests that hold on an empty profile. The others read the owner's canon, records or cards, so they
# stay home. kit/templates/tests/test_kit.py checks the kit as installed. tests/rows.py
# goes too, since a test copies the tracker through it. The tests of the tracker and of the presses write the
# Setup cards, the owner's name and the made days they need on their own copies, so they hold in a kit too. Together
# they ran 268 tests in 202 s inside a kit built on 14 Nov 2026.
TESTS = [
    "tests/__init__.py",
    "tests/rows.py",
    "tests/test_run_job.py",
    "tests/test_portable.py",
    "tests/test_tracker.py",
    "tests/test_run_action.py",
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
    # setup's draft of where it stopped: a friend's own answers before their profile is written, kept out of a kit they make
    "config/setup_draft.toml",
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
    "config/part_changes.toml", "config/setup.toml", "config/timers.toml", "cv/main_example.tex", ".claude/settings.json",
    ".claude/hooks/start.sh", "scripts/install_tools.sh", "scripts/install_tools.py", "scripts/kit_path.sh",
    "scripts/cv_analysis.py", "scripts/report.py", ".gitattributes",
    ".claude/skills/job-application-assistant/10-cv-analysis.md",
]
TOP = {"README.md": "README.md", "CLAUDE.md": "CLAUDE.md", "starter-prompt.md": "starter-prompt.md"}
# Engine files copied as they are, with no step of transform(): the new page's code uses the word his as a name, so a
# pronoun pass would break it. The check that ends build() still reads them and stops on a private word.
VERBATIM = ["scripts/page/*"]
TEXT = {".md", ".py", ".js", ".mjs", ".html", ".css", ".toml", ".json", ".txt", ".tex", ".cls", ".lens", ".sh", ".gitignore", ".gitkeep", ""}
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
        self.report_to = str(kit.get("report_to", "")).strip()
        words = [self.name, self.first, self.last, owner.get("email", ""), owner.get("website", ""),
                 owner.get("linkedin", ""), page.get("url", ""), *owner.get("phones", []), *kit.get("private", []),
                 *kit.get("private_case", [])]
        self.words = sorted({w.strip() for w in words if w and w.strip()}, key=len, reverse=True)
        self.case = set(kit.get("private_case", []))
        # Each word's pattern is made once, here: the export reads every line of every engine file, and a pattern made
        # for each word on each line took most of its time. One pattern for all the words of each case reads a text
        # first, and the words are looked for one by one only in a text that holds one of them.
        self._made = {w: self._make(w) for w in self.words}
        groups = (([w for w in self.words if w not in self.case], re.I), ([w for w in self.words if w in self.case], 0))
        self._any = [re.compile(r"(?<![^\W_])(?:" + "|".join(map(re.escape, ws)) + r")(?![^\W_])", flags)
                     for ws, flags in groups if ws]

    def _make(self, word):
        flags = 0 if word in self.case else re.I
        return re.compile(r"(?<![^\W_])" + re.escape(word) + r"(?![^\W_])", flags)

    def pattern(self, word):
        """The word, unless a letter or digit runs on into it. An underscore is a break, so a file
        name such as ada_resume_engine.js holds the word ada."""
        return self._made.get(word) or self._make(word)

    def found(self, text):
        if not any(p.search(text) for p in self._any):
            return []
        return [w for w in self.words if self._made[w].search(text)]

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


def section_end(lines, i):
    """The index of the line after the body of the heading at lines[i]: the next heading of its level or a higher one,
    outside a code fence, or the end."""
    heading = lines[i].strip()
    level = len(heading) - len(heading.lstrip("#"))
    j, fence = i + 1, False
    while j < len(lines):
        if lines[j].lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"^(#+) ", lines[j])
        if m and len(m.group(1)) <= level:
            break
        j += 1
    return j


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
        new = s.get("new_heading", heading)
        if s.get("keep"):
            lines[i] = new
            text = "\n".join(lines)
            continue
        j = section_end(lines, i)
        body = (TEMPLATES.parent / s["body"]).read_text(encoding="utf-8").rstrip("\n") if "body" in s else s.get("text", "")
        lines[i:j] = [new, "", body, ""]
        text = "\n".join(lines)
    return text


def kit_headings(rules):
    """{file: [heading]} of the sections of kit/export.toml whose body is the owner's own, each heading as a kit
    names it. A section that keeps its body (keep = true) holds the engine's words, so it is not one."""
    out = {}
    for s in rules.get("section", []):
        heading = s.get("new_heading") or s.get("heading")
        if heading and not s.get("keep"):
            out.setdefault(s["file"], []).append(heading)
    return out


def section_bodies(text, headings):
    """(frame, {heading: body}) of a text: the text with the body of each heading taken out and the heading kept, and
    each body, the lines between its heading and the next heading of its level or a higher one. A heading the text
    lacks has no body."""
    lines = text.split("\n")
    bodies, cut = {}, set()
    for h in headings:
        i = next((n for n, line in enumerate(lines) if line.strip() == h), None)
        if i is None:
            continue
        j = section_end(lines, i)
        bodies[h] = "\n".join(lines[i + 1:j])
        cut.update(range(i + 1, j))
    return "\n".join(line for n, line in enumerate(lines) if n not in cut), bodies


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


KEPT_HOME = re.compile(r"#\s*Kept home\b")
TOML_HEADER = re.compile(r"\[\[?[^\[\]]+\]\]?\s*(?:#.*)?")


def drop_kept_home(rel, text, report):
    """A block of a TOML file that opens on a comment line Kept home leaves the kit: that line and every line after
    it, up to the next blank line or table header. It holds the owner's own work outside the engine, such as the page's
    words for a folder of theirs or a file of their own that DENY keeps home, which a new owner never has. So the
    names stay in the owner's own file, and no line of kit/ names them. report gets a line for each block."""
    lines, kept, start = text.split("\n"), [], None
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if start is not None and (not s or TOML_HEADER.fullmatch(s)):
            report.append(f"{rel}: left out {n - start} lines kept home, from line {start}")
            start = None
            if not s and kept and not kept[-1].strip():
                continue  # a block between two blank lines leaves one of them, not two
        if start is None and KEPT_HOME.match(s):
            start = n
        if start is None:
            kept.append(line)
    if start is not None:
        report.append(f"{rel}: left out {len(lines) + 1 - start} lines kept home, from line {start}")
    return "\n".join(kept)


TOML_STRING = re.compile(r'"((?:[^"\\\n]|\\.)*)"')


def drop_items(rel, text, owner, report):
    """Each item of a TOML list that is a private word, whole, leaves its list: the owner's town leaves the places of
    the page's words, where a redaction would put the word candidate among them. An item is a string with [ or a comma
    before it and a comma or ] after it, spaces and line ends between. It leaves with the comma after it, or with the
    one before it when it ends the list. A value of a key, or a string that holds more than the word, is left to the
    redaction of transform()."""
    cuts = []
    for m in TOML_STRING.finditer(text):
        item = m.group(1)
        if not any(owner.pattern(w).fullmatch(item) for w in owner.found(item)):
            continue
        before = text[:m.start()].rstrip(" \t\n")
        after = text[m.end():].lstrip(" \t\n")
        if not before or before[-1] not in "[," or not after or after[0] not in ",]":
            continue
        if after[0] == ",":
            end = m.end() + text[m.end():].index(",") + 1
            end += len(text[end:]) - len(text[end:].lstrip(" \t"))
            cuts.append((m.start(), end))
        else:
            cuts.append((len(before) - 1 if before[-1] == "," else m.start(), m.end()))
        report.append(f"{rel}: dropped the list item {item}")
    merged = []  # two items side by side may share the comma between them
    for start, end in sorted(cuts):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    for start, end in reversed(merged):  # from the end, so the places before each cut stay where they were
        text = text[:start] + text[end:]
    return text


def rename(text, old, new):
    """A path of kit/export.toml [rename] by its whole path, then by its file name where that stands alone, as a key of
    the page's words names a file: profile/own_words.md and own_words.md both read as the new name."""
    text = text.replace(old, new)
    a, b = Path(old).name, Path(new).name
    if a != b:
        text = re.sub(r"(?<![\w/.\-])" + re.escape(a) + r"(?![\w\-])", lambda m: b, text)
    return text


def transform(rel, text, owner, rules, report):
    """One engine file's text as the kit holds it. report gets a line for each line dropped or word redacted."""
    suffix = Path(rel).suffix
    prose, latex = suffix in PROSE, suffix in LATEX
    if suffix == ".toml":
        text = drop_kept_home(rel, text, report)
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
    if suffix == ".toml":
        text = drop_items(rel, text, owner, report)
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


KIT_EVERY = "every 12 hours from 08:00 to 20:00"  # a new kit's press timer runs twice a day (D1 and C3 of T27 session 5)


def reset_controls(text, rules):
    """The switches with the owner's values reset, every timed job off, the press timer at twice a day (KIT_EVERY), and
    the values section added. The owner's own [values] rulings stay home: the kit's template takes their place, so a
    new owner starts from its defaults."""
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
            elif full == "schedule.pickup.every":
                line = f"{k.group(1)} = {toml_value(KIT_EVERY)}"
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


REPORT_FILE = "config/report.toml"
START_HERE = "Start here.html"
MANIFEST_FILE = "config/kit_manifest.json"
# The files the manifest names no sha of: the tracker and the report address are written new for each kit, and the
# manifest cannot name itself.
UNHASHED = ("job_search_tracker.xlsx", REPORT_FILE, MANIFEST_FILE)
# The files whose text the manifest keeps whole, beside the files of the sections of kit/export.toml: a newer kit
# merges a friend's change to them by line, card or switch (scripts/kit_update.py).
MANIFEST_TEXTS = ["config/boards/*.txt", "config/setup.toml", "config/eyes.toml", "config/controls.toml"]


REPORT_ADDRESS = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"


def report_line(to):
    """The one line of config/report.toml that may hold the owner's address."""
    return f'to = "{to}"'


def report_toml(to, made):
    """config/report.toml for a new kit: the day it was made, and the address problem reports go to, when the owner
    set one."""
    lines = ["# Where a problem report goes: the person who made this kit. Written when the kit was made, never by hand.",
             "# Read by scripts/report.py. An empty to means the report is sent another way, by the person.",
             f'made = "{made.isoformat()}"']
    lines.append(report_line(to) if re.fullmatch(REPORT_ADDRESS, to or "") else 'to = ""')
    return "\n".join(lines) + "\n"


OS_LEAD = re.compile(r"^\*\*(Mac|Windows|Linux):\*\*")
OS_WORDS = [("mac", re.compile(r"(?i)\bon a mac\b|\bmac only\b")), ("windows", re.compile(r"(?i)\bon windows\b")),
            ("linux", re.compile(r"(?i)\bon linux\b"))]
STEP = re.compile(r"Step (\d+) of (\d+): (.*)")


def inline(text):
    """One line of the README as HTML: escaped first, then code, bold, links and bare web addresses."""
    text = re.sub(r"\*\*(.+?)\*\*", "\x01\\1\x02", text)  # bold first, so a bold run may hold a code span
    out, parts = [], re.split(r"(`[^`]+`)", text)
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        s = html.escape(part, quote=False)
        links = []

        def keep(m):
            links.append(f'<a href="{m.group(2)}">{m.group(1)}</a>')  # s is escaped already
            return f"\x00{len(links) - 1}\x00"
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", keep, s)

        def bare(m):
            url, tail = m.group(0), ""
            while url and url[-1] in ".,:;)'":
                url, tail = url[:-1], url[-1] + tail
            return f'<a href="{url}">{url}</a>{tail}'
        s = re.sub(r"https?://[^\s<\"]+", bare, s)
        s = re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], s)
        out.append(s)
    return "".join(out).replace("\x01", "<strong>").replace("\x02", "</strong>")


def os_of(text, first_cell=None):
    """The one system a line is for, or None: a lead **Mac:**, or a few words such as on Windows."""
    m = OS_LEAD.match(text.strip())
    if m:
        return m.group(1).lower()
    hits = [name for name, rx in OS_WORDS if rx.search(first_cell if first_cell is not None else text[:40])]
    if first_cell is None and len([name for name, rx in OS_WORDS if rx.search(text)]) > 1:
        return None  # a line that names two systems is for everyone, such as 3 GB on a Mac and 2 GB on Windows
    return hits[0] if len(hits) == 1 else None


def attr(os_name):
    return f' data-os="{os_name}"' if os_name else ""


COUNT_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine"}
PIC = re.compile(r'<template data-pic="(\d+)"((?: data-(?:after|os)="[^"]*")*)>(.*?)</template>\n?', re.S)
PIC_ATTR = re.compile(r' data-(after|os)="([^"]*)"')


def plain(text):
    """A README line without its bold marks, to match the words a picture's data-after names."""
    return text.replace("**", "").strip()


PRICE_FACT = "pro-price"  # the fact of config/usage_facts.toml that every dollar figure of the README is
# The lines of the README that say a fact in words, each by its bold lead, and the fact of config/usage_facts.toml whose
# sentences it says word for word (cost-4 of the check before the merge of T27 session 5)
README_FACTS = {"Two limits you can see": "limit-reset", "When a limit is reached": "limit-reached",
                "Paid extra usage": "paid-extra"}


def facts_said(readme):
    """Each line of README_FACTS says every sentence of its fact's words, word for word, or this stops with ValueError:
    a lead the README lost, a fact config/usage_facts.toml lost, or a sentence either one changed. A line may say more
    around them, such as what setup does. With no facts file, nothing is checked."""
    facts = {f.get("id"): f for f in load_toml(ROOT / "config" / "usage_facts.toml").get("fact", [])}
    if not facts:
        return
    said = {m.group(1): plain(m.group(0)[2:]) for m in re.finditer(r"(?m)^- \*\*([^*]+?):\*\* .+$", readme)}
    for lead, fid in README_FACTS.items():
        if lead not in said:
            raise ValueError(f"README has no line {lead}:, which says the fact {fid} of config/usage_facts.toml")
        if fid not in facts:
            raise ValueError(f"README line {lead}: says the fact {fid}, which config/usage_facts.toml does not hold")
        for s in re.split(r"(?<=[.?!])\s+", str(facts[fid].get("words", "")).strip()):
            if s not in said[lead]:
                raise ValueError(f"README line {lead}: does not say {s!r}, from the fact {fid} of config/usage_facts.toml")


def price(readme, made):
    """The note Start here puts after the price, or "". Each dollar figure of the README must be a value of the fact
    pro-price of config/usage_facts.toml, read from Anthropic's page on its day, or this stops with ValueError. A kit
    made more than checked_within_days after that day says when the price was read, and To be checked, as the page
    says of a stale fact. With no such fact, nothing is checked."""
    path = ROOT / "config" / "usage_facts.toml"
    facts = load_toml(path) if path.exists() else {}
    fact = next((f for f in facts.get("fact", []) if f.get("id") == PRICE_FACT), None)
    if fact is None:
        return ""
    wrong = [x for x in re.findall(r"\$(\d+)", readme) if int(x) not in fact["value"]]
    if wrong:
        raise ValueError(f"README names ${wrong[0]}, a price the fact {PRICE_FACT} of config/usage_facts.toml does not "
                         f"hold: {fact['words']}")
    checked = dt.date.fromisoformat(fact["checked"])
    if (made - checked).days <= facts.get("checked_within_days", 30):
        return ""
    return f"The price was read from Anthropic's page on {checked.day} {checked:%B %Y}. To be checked."


def start_here(readme, made):
    """Start here.html: the README as a page, one section per heading, the steps as cards marked data-step, each
    system's lines marked so the page shows only the friend's system, the quick way of step 4 as a box the page fills,
    and each picture of the shell inside its step's card. Step 4's way by hand, from Nothing opened? to the line on
    older versions, sits in a <details data-byhand>, and each part after the last step in a <details data-part>. Both
    are open in the HTML, so a page with no script shows them, and the script folds them while one step shows. A
    price past its check gets the note of price() after the first paragraph that names it, in a part whose heading
    names a price. Each line of README_FACTS must say its fact (facts_said)."""
    shell = (KIT / "start_here.html").read_text(encoding="utf-8")
    facts_said(readme)
    note, title = price(readme, made), ""
    pics = {}
    for m in PIC.finditer(shell):
        attrs = dict(PIC_ATTR.findall(m.group(2)))
        pics.setdefault(m.group(1), []).append({"after": attrs.get("after"), "os": attrs.get("os"),
                                               "html": m.group(3).strip(), "placed": False})
    shell = PIC.sub("", shell)
    lines = readme.split("\n")
    body, nav, i, open_section = [], [], 0, False
    in_step, label_os, steps = None, None, []
    folds = []  # what close_section closes before </section>: the way by hand, a part's <details>

    def step_words(html_text):
        """In step 2, the words your home folder are marked, so the page can write the real one after the first of them."""
        if in_step != "2":
            return html_text
        return re.sub(r"(?i)\b(your home folder)\b", r'<span class="home">\1</span>', html_text)

    def pic_html(n, pic):
        pic["placed"] = True
        return f'<div class="pic" data-pic="{n}"{attr(pic["os"])}>{pic["html"]}</div>'

    def after_block(source):
        """Pictures of this step whose data-after names the start of the block just written."""
        for pic in pics.get(in_step, []):
            if not pic["placed"] and pic["after"] and plain(source).startswith(plain(pic["after"])):
                body.append(pic_html(in_step, pic))

    def close_section():
        if in_step:
            for pic in pics.get(in_step, []):
                if not pic["placed"] and not pic["after"]:
                    body.append(pic_html(in_step, pic))
        while folds:
            body.append(folds.pop())
        body.append("</section>")

    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip() or line.startswith("# "):
            i += 1
            continue
        if line.startswith("## "):
            if open_section:
                close_section()
            title = line[3:].strip()
            anchor = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            m = STEP.fullmatch(title)
            in_step, label_os = (m.group(1) if m else None), None
            if m:
                steps.append((int(m.group(1)), int(m.group(2))))
                body.append(f'<section class="step" id="{anchor}" data-step="{m.group(1)}"><h2><span class="num">{m.group(1)}</span>'
                            f'{inline(m.group(3))}<span class="of">Step {m.group(1)} of {m.group(2)}</span></h2>')
                if m.group(1) == "1":
                    nav.append(f'<a href="#{anchor}">The {COUNT_WORDS.get(int(m.group(2)), m.group(2)).lower()} steps</a>')
            elif steps:  # a part after the steps: open here, folded by the script while one step shows
                body.append(f'<section id="{anchor}" class="part"><details data-part open><summary><h2>{inline(title)}</h2>'
                            '</summary>')
                folds.append("</details>")
                nav.append(f'<a href="#{anchor}">{inline(title)}</a>')
            else:
                body.append(f'<section id="{anchor}"><h2>{inline(title)}</h2>')
                nav.append(f'<a href="#{anchor}">{inline(title)}</a>')
            open_section = True
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, rest = rows[0], rows[1:]
            out = ['<div class="table"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"]
            for r in rest:
                out.append(f"<tr{attr(os_of(r[0], r[0]))}>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            body.append("".join(out) + "</tbody></table></div>")
            label_os = None
            continue
        if re.match(r"^- ", line) or re.match(r"^\d+\. ", line):
            ordered = bool(re.match(r"^\d+\. ", line))
            items = []
            while i < len(lines) and (re.match(r"^\d+\. " if ordered else r"^- ", lines[i]) or lines[i].startswith("  ")):
                if lines[i].startswith("  ") and items:
                    items[-1] += " " + lines[i].strip()
                else:
                    items.append(re.sub(r"^(?:- |\d+\. )", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            body.append(f"<{tag}{attr(label_os)}>" + "".join(f"<li{attr(os_of(x))}>{step_words(inline(x))}</li>" for x in items)
                        + f"</{tag}>")
            label_os = None
            after_block(items[0])
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||- |\d+\. )", lines[i]):
            para.append(lines[i].strip())
            i += 1
        text = " ".join(para)
        if in_step == "4" and text.startswith("**The quick way.**"):
            body.append('<div id="open-claude" class="shortcut"><p>Open in Claude is a button this page makes with its own '
                        'script. If you see no button here, use the way under Nothing opened? below.</p></div>')
            after_block(text)
            continue
        if in_step == "4" and text.startswith("**Nothing opened?**"):
            body.append('<details class="byhand" data-byhand open><summary>Nothing opened? Do it by hand</summary>')
            folds.append("</details>")
        label = OS_LEAD.fullmatch(text)
        if label:  # a line that is only **Mac:** names the system of the list under it
            label_os = label.group(1).lower()
            body.append(f'<p class="for"{attr(label_os)}>{inline(text)}</p>')
            after_block(text)
            continue
        label_os = None
        cls = ' class="see"' if text.startswith("You will see") else ""
        body.append(f"<p{cls}{attr(os_of(text))}>{step_words(inline(text))}</p>")
        if note and "$" in title and "$" in text:
            body.append(f"<p>{html.escape(note)}</p>")
            note = ""
        after_block(text)
        if in_step == "4" and text.startswith("If those buttons sit above the message box") and folds:
            body.append(folds.pop())
    if open_section:
        close_section()
    count = len(steps)
    if not count or [n for n, _ in steps] != list(range(1, count + 1)) or any(m != count for _, m in steps):
        raise ValueError(f"README steps must run Step 1 of M to Step M of M, found {steps}")
    lost = [f"step {n}" + (f" after {p['after']!r}" if p["after"] else "") for n, ps in pics.items() for p in ps if not p["placed"]]
    if lost:
        raise ValueError("Start here pictures with no place: " + ", ".join(lost))
    page = (shell.replace("{{MADE}}", f"{made.day} {made:%B %Y}").replace("{{NAV}}", " ".join(nav))
            .replace("{{COUNT}}", COUNT_WORDS.get(count, str(count))).replace("{{STEPS}}", str(count)))
    return page.replace("{{BODY}}", "\n".join(body))


def manifest(out, made, rules):
    """config/kit_manifest.json of the kit in out: the day it was made, the sha256 of each file as it ships but those of
    UNHASHED, and the text of each file of MANIFEST_TEXTS and of the sections of kit/export.toml."""
    texts = set(kit_headings(rules))
    data = {"made": made.isoformat(), "files": {}, "texts": {}}
    for p in sorted(out.rglob("*")):
        rel = p.relative_to(out).as_posix()
        if not p.is_file() or rel in UNHASHED:
            continue
        raw = p.read_bytes()
        data["files"][rel] = hashlib.sha256(raw).hexdigest()
        if rel in texts or matches(rel, MANIFEST_TEXTS):
            data["texts"][rel] = raw.decode("utf-8")
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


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
        if p.relative_to(folder).as_posix() == REPORT_FILE and owner.report_to:
            text = "\n".join(l for l in text.split("\n") if l.strip() != report_line(owner.report_to))
        left = owner.found(text)
        if left:
            hits.append((p.relative_to(folder).as_posix(), left))
    return hits


def build(out, make_zip=False, root=None):
    """Write the kit into out. Returns the report lines. Stops when out holds files or a private word is left.
    root is the folder the engine files are read from, this repo unless a test gives another. The templates, kit/
    and the tracker's sheets are always this repo's."""
    root = Path(root).resolve() if root else ROOT
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty. Give a new or empty folder.")
    if out == ROOT or ROOT in out.parents and not str(out).startswith(str(ROOT / "dist")):
        raise SystemExit(f"{out} is inside the repo. Use dist/<name> or a folder outside it.")
    owner = Owner(load_toml(ME))
    if owner.report_to and not re.fullmatch(REPORT_ADDRESS, owner.report_to):
        raise SystemExit(f"report_to under [kit] in config/me.toml is not one plain email address: {owner.report_to!r}. "
                         "Write it as name@example.org, or leave it empty for no address.")
    rules = load_toml(EXPORT)
    renames = rules.get("rename", {})
    templates = template_files()
    missing = [t for t in MUST_TEMPLATE if t not in templates]
    if missing:
        raise SystemExit(f"Missing templates in kit/templates: {', '.join(missing)}")
    report = []
    out.mkdir(parents=True, exist_ok=True)
    for rel in engine_files(root):
        if rel in templates:
            continue
        src = root / rel
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not is_text(src) or matches(rel, VERBATIM):
            shutil.copy2(src, dest)
            continue
        text = src.read_text(encoding="utf-8")
        for old, new in renames.items():
            text = rename(text, old, new)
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
    made = dt.date.today()
    (out / REPORT_FILE).write_text(report_toml(owner.report_to, made), encoding="utf-8")
    (out / START_HERE).write_text(start_here((KIT / "README.md").read_text(encoding="utf-8"), made), encoding="utf-8")
    (out / MANIFEST_FILE).write_text(manifest(out, made, rules), encoding="utf-8")  # last, so it names every file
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
