#!/usr/bin/env python3
"""The CV analysis: check a file of the shape in 10-cv-analysis.md against the CV it read.

Usage
  python3 scripts/cv_analysis.py check <analysis.md> [<cv file>]   print each problem and exit 1, or OK and exit 0
  python3 scripts/cv_analysis.py text [<cv file>]                   print the CV's text as the check reads it

With no CV file it takes the first CV in documents/cv, then in documents/. With none there, check reads the
section "## The CV as read" that a guide page keeps at the end of its file. A PDF is read with pdftotext,
or with PyMuPDF where pdftotext is missing. A Word file (.docx) or an OpenDocument file (.odt) is read with
Python's own zip and XML modules, on any system, with nothing to install. An old Word file (.doc) or an RTF
file is read with textutil where there is one, which is on a Mac, and otherwise it asks for a PDF in one line.
A .md or .txt file is read as it is.

What it checks: the five header lines, the seven headings in order, that every quote (CV: "...") in parts
1 to 5 is in the CV, that every number in a line's own words is written in the CV, two to four lanes, three
to eight titles, one to seven fixes, the ten groups of part 6, and no dash, semicolon or banned word in the
file's own words. A guide's file must end with its CV text.
"""
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHAPE = "Shape: cv-analysis 1"
HEADINGS = [
    "## 1. Who the CV shows",
    "## 2. Strongest lanes",
    "## 3. The gap",
    "## 4. Roles that fit",
    "## 5. What the CV lacks",
    "## 6. What the CV answers and leaves open",
    "## 7. Their word",
]
HEADER = [SHAPE, "Made by: ", "Date: ", "CV: ", "Confirmed: "]
GROUPS = ["Identity", "Roles", "Places", "Work rights", "Money and level", "Values",
          "Languages", "Availability", "Strengths and stories", "Mailbox and voice"]
BANNED = ["leverage", "utilize", "spearhead", "synergy", "passionate", "dynamic",
          "results-driven", "proven track record", "seasoned", "world-class", "cutting-edge"]
AS_READ = "\n## The CV as read\n"
QUOTE = re.compile(r'\(CV: ["\u201c]([^"\u201d]+)["\u201d]\)')  # straight or curly marks: a guide page may write either
NO_LINE = "(CV: no line)"
CV_SUFFIXES = {".pdf", ".docx", ".doc", ".rtf", ".odt", ".md", ".txt"}


def norm(s):
    """Text as compared: one form of each letter, straight quotes, single spaces, lower case."""
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"').replace("­", "")
    return re.sub(r"\s+", " ", s).strip().lower()


def find_cv():
    """The first CV file in documents/cv, then in documents/, by name. None when there is none."""
    for folder in (ROOT / "documents" / "cv", ROOT / "documents"):
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() in CV_SUFFIXES and p.name.lower() not in ("readme.md", "cv_analysis.md"):
                    return p
    return None


def cv_text(path):
    """The text of a CV file. Raises SystemExit with a plain line when it cannot be read."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".md", ".txt"):
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        if shutil.which("pdftotext"):
            return subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
        try:
            import pymupdf as fitz
        except ImportError:
            raise SystemExit("No PDF reader yet: run sh scripts/install_tools.sh")
        try:
            with fitz.open(path) as doc:
                return "\n".join(page.get_text() for page in doc)
        except (RuntimeError, ValueError) as e:  # a locked or broken PDF
            raise SystemExit(f"Cannot read {path}: {e}. Save it again as a PDF or a Word file, or paste its text.") from e
    if suffix in (".docx", ".odt"):
        return zipped_text(path)
    if suffix in (".doc", ".rtf"):
        if not shutil.which("textutil"):
            raise SystemExit(f"{path.name}: this kind of file is read only on a Mac. Save the CV as a PDF and put it in documents/cv.")
        return subprocess.run(["textutil", "-convert", "txt", "-stdout", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    raise SystemExit(f"{path.name}: a CV is a PDF, a Word file or a text file.")


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
STYLE = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
PART_MAX = 50 * 1024 * 1024  # a part this large is no CV


def _word_lines(el, lines, buf):
    """The text of a Word part, one paragraph a line. Field codes, deleted text, tab stops and the copy a text box
    keeps for old readers are left out."""
    for ch in el:
        tag = ch.tag
        if tag == W + "p":
            inner = []
            _word_lines(ch, lines, inner)
            lines.append("".join(inner))
        elif tag == W + "t":
            buf.append(ch.text or "")
        elif tag == W + "tab":
            buf.append("\t")
        elif tag in (W + "br", W + "cr"):
            buf.append("\n")
        elif tag == W + "noBreakHyphen":
            buf.append("-")
        elif tag in (W + "pPr", W + "rPr", W + "instrText", W + "delText", MC + "Fallback"):
            continue
        else:
            _word_lines(ch, lines, buf)


def _odf_lines(el, lines, buf):
    """The text of an OpenDocument part, one paragraph or heading a line, with its spaces, tabs and line breaks."""
    if el.text:
        buf.append(el.text)
    for ch in el:
        tag = ch.tag
        if tag in (TEXT + "p", TEXT + "h"):
            inner = []
            _odf_lines(ch, lines, inner)
            lines.append("".join(inner))
        elif tag == TEXT + "s":
            buf.append(" " * int(ch.get(TEXT + "c", "1") or 1))
        elif tag == TEXT + "tab":
            buf.append("\t")
        elif tag == TEXT + "line-break":
            buf.append("\n")
        elif tag in (OFFICE + "annotation", TEXT + "note-citation", TEXT + "tracked-changes"):
            pass
        else:
            _odf_lines(ch, lines, buf)
        if ch.tail:
            buf.append(ch.tail)


def zipped_text(path):
    """The text of a .docx or .odt file, read with zipfile and XML only. A Word file gives its headers, its body and
    its footers, in that order, since a CV often keeps the name and contacts in the header. An OpenDocument file gives
    its page headers and footers from styles.xml, then its body. Raises SystemExit with a plain line when the file is
    not one of them."""
    path = Path(path)
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            def part(name):
                if z.getinfo(name).file_size > PART_MAX:
                    raise SystemExit(f"{path.name}: a part of this file is too large to be a CV. Save it as a PDF.")
                return ET.fromstring(z.read(name))
            lines = []
            if "word/document.xml" in names:
                heads = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n))
                feet = sorted(n for n in names if re.fullmatch(r"word/footer\d*\.xml", n))
                for name in heads + ["word/document.xml"] + feet:
                    _word_lines(part(name), lines, [])
            elif "content.xml" in names:
                if "styles.xml" in names:
                    styles = part("styles.xml")
                    for tag in ("header", "header-left", "footer", "footer-left"):
                        for el in styles.iter(STYLE + tag):
                            _odf_lines(el, lines, [])
                body = part("content.xml").find(OFFICE + "body")
                if body is not None:
                    _odf_lines(body, lines, [])
            else:
                raise SystemExit(f"{path.name}: this is not a Word or OpenDocument file inside. Save the CV as a PDF.")
    except (zipfile.BadZipFile, ET.ParseError, KeyError) as e:
        raise SystemExit(f"{path.name}: cannot be read ({e}). Save the CV as a PDF, or paste its text.") from e
    return "\n".join(line.rstrip() for line in lines).strip() + "\n"


def sections(text):
    return {s.split("\n", 1)[0]: s for s in re.split(r"\n(?=## )", text)}


def problems(text, cv):
    """Every problem of the analysis text against the CV text, as plain lines. Empty when it is clean."""
    out = []
    cv_n = norm(cv)
    head = text.split("\n## 1.", 1)[0]
    for key in HEADER:
        if not re.search(r"(?m)^" + re.escape(key), head):
            out.append(f"header line missing: {key.strip()}")
    pos = 0
    for h in HEADINGS:
        i = text.find("\n" + h + "\n", pos)
        if i < 0:
            out.append(f"heading missing or out of order: {h}")
        else:
            pos = i
    if re.search(r"(?m)^Made by: guide", head) and AS_READ not in text:
        out.append("a guide's file must end with ## The CV as read")
    # part 7 keeps the candidate's own words as they said them, so the style checks stop before it
    own_text = QUOTE.sub("", text.split(AS_READ, 1)[0].split("\n" + HEADINGS[6] + "\n", 1)[0])
    own_text = re.sub(r"(?m)^\|[-| :]+\|\s*$", "", own_text)  # a table's rule line is no dash
    for bad, name in (("—", "an em dash"), ("–", "an en dash"), ("--", "a double hyphen"), (";", "a semicolon")):
        if bad in own_text:
            out.append(f"{name} in the analysis's own words")
    for w in BANNED:
        if re.search(r"\b" + re.escape(w) + r"\b", own_text, re.I):
            out.append(f"a banned word in the analysis's own words: {w}")
    body = sections(text.split(AS_READ, 1)[0])
    quotes = 0
    for h in HEADINGS[:5]:
        for line in body.get(h, "").split("\n")[1:]:
            row = line.startswith("|") and not re.match(r"\|\s*(?::?-|Title\b)", line)
            if not (line.startswith("- ") or re.match(r"\d+\. ", line) or row):
                continue
            found = QUOTE.findall(line)
            if not found and NO_LINE not in line:
                out.append(f"a line with no quote from the CV in {h[3:]}: {line[:70]}")
            for q in found:
                quotes += 1
                if norm(q) not in cv_n:
                    out.append(f'a quote the CV does not hold: "{q}"')
            # a number in the analysis's own words must stand in a quote on the same line, so a changed figure
            # cannot borrow a number written elsewhere in the CV
            quoted = set(re.findall(r"\d+", norm(" ".join(found))))
            rest = re.sub(r"Lanes? \d+(?:(?:,| and| or| to) \d+)*|Best proofs? \d+(?:(?:,| and| or| to) \d+)*|"
                          r"[Pp]arts? \d+(?:(?:,| and| or| to) \d+)*|^\d+\. ", "", QUOTE.sub("", line))
            for n in re.findall(r"\d+", rest):
                if n not in quoted:
                    out.append(f"the number {n} is in no quote on its line: {line[:70]}")
    lanes = re.findall(r"(?m)^### Lane \d+: ", body.get(HEADINGS[1], ""))
    if not 2 <= len(lanes) <= 4:
        out.append(f"{len(lanes)} lanes, where the shape wants 2 to 4")
    rows = [l for l in body.get(HEADINGS[3], "").split("\n") if l.startswith("|") and not re.match(r"\|\s*(?::?-|Title\b)", l)]
    if not 3 <= len(rows) <= 8:
        out.append(f"{len(rows)} titles, where the shape wants 3 to 8")
    fixes = re.findall(r"(?m)^\d+\. \*\*", body.get(HEADINGS[4], ""))
    if not 1 <= len(fixes) <= 7:
        out.append(f"{len(fixes)} fixes, where the shape wants 1 to 7")
    six = body.get(HEADINGS[5], "")
    for g in GROUPS:
        if not re.search(r"(?m)^- \*\*" + re.escape(g) + r":\*\* (answered|partly|open)\b", six):
            out.append(f"part 6 lacks the group {g} marked answered, partly or open")
    return out, {"quotes": quotes, "lanes": len(lanes), "titles": len(rows), "fixes": len(fixes)}


def check(analysis, cv_file=None):
    text = Path(analysis).read_text(encoding="utf-8")
    cv_file = cv_file or find_cv()
    if cv_file:
        cv = cv_text(cv_file)
    elif AS_READ in text:
        cv = text.split(AS_READ, 1)[1]
    else:
        print("No CV to check against: put it in documents/cv, or keep ## The CV as read at the end of the file.")
        return 1
    found, counts = problems(text, cv)
    for p in found:
        print("PROBLEM:", p)
    if found:
        return 1
    print(f"OK: {counts['quotes']} quotes found in the CV, {counts['lanes']} lanes, {counts['titles']} titles, {counts['fixes']} fixes")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check"] and len(argv) in (2, 3):
        return check(argv[1], argv[2] if len(argv) == 3 else None)
    if argv[:1] == ["text"] and len(argv) in (1, 2):
        path = argv[1] if len(argv) == 2 else find_cv()
        if not path:
            print("No CV in documents/cv or documents/.")
            return 1
        print(cv_text(path))
        return 0
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main())
