#!/usr/bin/env python3
"""A problem report for the person who made this kit: what went wrong, in the person's own words, with the facts that
help and nothing private.

Usage
  python3 scripts/report.py make "<what happened>" [--step "<where it happened>"] [--error "<the error line>"]
      write the report to dist/reports/report-<time>.txt and print it, so Claude shows it before anything else
  python3 scripts/report.py mail <file>
      open a new email in the person's own mail app, to the address in config/report.toml, with the report in it.
      Nothing is sent: they read it and press Send. With no address, it says to send the text another way.

What goes in: their words, where it happened and the error line, each as given. Then the date, the computer's system,
its version and its chip, the day the kit was made (config/report.toml, made), whether setup ran (a name is set, a page
is made, a record of changes is there), and the lines of the install check. What never goes in: the CV, the profile, the
tracker, a company, a role, a file under documents, the page link.

What is taken out, everywhere: the person's own name, email, phones, website, LinkedIn and page link, and every word of
[kit] private and private_case in config/me.toml, become [private]. A web address counts with or without its https://
and www., and a phone with or without its country code. Any email address, phone number or web address left becomes
[removed]. The home folder's path becomes ~, and the user name of the computer becomes [user]. The screen Claude shows
before anything leaves is the real guard, since their words can hold anything.

It runs on any Python 3. Before the kit's own Python is in, a computer's older Python reads the two config files with a
small reader of plain key = "text" and key = ["list"] lines, which is all they hold.

The kit's rule stands: Claude never sends mail. mail only opens a new message in their own mail app, after their yes.
"""
import argparse
import datetime as dt
import os
import platform
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python before 3.11, such as the one a Mac ships
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent
ME = ROOT / "config" / "me.toml"
REPORT = ROOT / "config" / "report.toml"
OUT = ROOT / "dist" / "reports"
SUBJECT = "Job search kit: a problem report"
# The longest mailto: link opened. Mail apps and browsers differ, and about 2000 characters opens everywhere tried.
MAIL_CAP = 1800

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
WEB = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
PHONE = re.compile(r"(?<![\w+])\+\d[\d ()./-]{6,}\d(?!\w)"            # +32 470 12 34 56
                   r"|(?<![\w.])\(?\d{3}\)?[ ./-]\d{3}[ ./-]\d{3,4}(?![\w.])"  # 555 123 4567
                   r"|(?<![\w.+-])0\d(?:[ ./-]?\d){7,10}(?![\w.])")       # 0470 12 34 56, 0470123456
SEP = r"[\s./()-]*"
STRING = r'"((?:[^"\\]|\\.)*)"'


def plain_toml(text):
    """The plain lines of a TOML file, for a Python with no tomllib: [section], key = "text", key = ["a", "b"], a list
    over several lines too. Anything else is skipped."""
    data, table, key, buf, into = {}, None, None, "", None
    unq = lambda v: v.replace('\\"', '"').replace("\\\\", "\\")
    for line in text.splitlines():
        if key:
            buf += " " + line
            if "]" in line.split("#")[0]:
                into[key] = [unq(v) for v in re.findall(STRING, buf)]
                key = None
            continue
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[([\w.-]+)\]", line)
        if m:
            table = data.setdefault(m.group(1), {})
            continue
        m = re.match(r"([\w-]+)\s*=\s*(.*)$", line)
        if not m:
            continue
        where = data if table is None else table
        k, v = m.groups()
        if v.startswith('"'):
            q = re.match(STRING, v)
            if q:
                where[k] = unq(q.group(1))
        elif v.startswith("["):
            if "]" in v.split("#")[0]:
                where[k] = [unq(x) for x in re.findall(STRING, v)]
            else:
                into, key, buf = where, k, v
    return data


def load(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return {}
    if tomllib is None:
        return plain_toml(text)
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}


def bare(url):
    """A web address with its https:// and www. taken off, and no / at its end."""
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", str(url).strip(), flags=re.I).rstrip("/")


def private_words(me):
    """[(word, case sensitive)] the person never wants in a report, longest first. A part of the name in lower case,
    such as de or van, is left to the whole name, and a part of three letters or fewer counts only as written."""
    owner, page, kit = me.get("owner", {}), me.get("page", {}), me.get("kit", {})
    name = str(owner.get("name", "")).strip()
    urls = [u for u in (owner.get("website", ""), owner.get("linkedin", ""), page.get("url", "")) if str(u).strip()]
    words = [name, owner.get("email", ""), *urls, *[bare(u) for u in urls],
             *owner.get("phones", []), *kit.get("private", [])]
    out = {str(w).strip(): False for w in words if str(w).strip() and len(str(w).strip()) > 1}
    for part in [*name.split(), str(owner.get("first_name", "")).strip()]:
        if len(part) > 1 and part != part.lower():
            out.setdefault(part, len(part) <= 3)
    out.update({str(w).strip(): True for w in kit.get("private_case", []) if str(w).strip()})
    return sorted(out.items(), key=lambda kv: len(kv[0]), reverse=True)


def phone_patterns(me):
    """One pattern a phone, matching its last eight digits with any spacing, and whatever digits come before them,
    so +32 470 12 34 56, 0470 12 34 56 and 0470123456 are all the same phone."""
    out = []
    for phone in me.get("owner", {}).get("phones", []):
        digits = re.sub(r"\D", "", str(phone))
        if len(digits) >= 8:
            tail = SEP.join(digits[-8:])
            out.append(re.compile(r"(?<![\w])(?:\+?\d" + SEP + r"){0,6}" + tail + r"(?!\d)"))
    return out


def home_forms():
    """The home folder's path as each kind of tool prints it, longest first."""
    home = str(Path.home())
    forms = {home, home.replace("\\", "/")}
    m = re.match(r"([A-Za-z]):[\\/](.*)", home)
    if m:  # Git Bash prints C:\Users\x as /c/Users/x
        forms.add(f"/{m.group(1).lower()}/{m.group(2).replace(chr(92), '/')}")
    return sorted((f for f in forms if len(f) > 1), key=len, reverse=True)


def redact(text, words, phones=()):
    """text with the person's private words, any address, number or link, and the home folder taken out."""
    for form in home_forms():
        text = text.replace(form, "~")
    for pattern in phones:
        text = pattern.sub("[private]", text)
    for word, case in words:
        flags = 0 if case else re.I
        text = re.sub(r"(?<![^\W_])" + re.escape(word) + r"(?![^\W_])", "[private]", text, flags=flags)
    text = EMAIL.sub("[removed]", text)
    text = WEB.sub("[removed]", text)
    text = PHONE.sub("[removed]", text)
    user = Path.home().name
    if len(user) > 2:
        text = re.sub(r"(?<![^\W_])" + re.escape(user) + r"(?![^\W_])", "[user]", text, flags=re.I)
    return text


def system_line():
    """The computer's system, its version and its chip, as one line."""
    name, machine = platform.system(), platform.machine()
    if name == "Darwin":
        return f"macOS {platform.mac_ver()[0] or platform.release()}, {machine}"
    if name == "Windows":
        return f"Windows {platform.release()} (build {platform.version()}), {machine}"
    if name == "Linux":
        pretty = ""
        try:
            for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
                if line.startswith("PRETTY_NAME="):
                    pretty = line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
        return f"{pretty or 'Linux ' + platform.release()}, {machine}"
    return f"{name} {platform.release()}, {machine}"


def install_lines():
    """The install check's lines, or one line that says it could not run."""
    script = ROOT / "scripts" / "install_tools.py"
    try:
        r = subprocess.run([sys.executable, str(script), "check"], cwd=ROOT, capture_output=True, text=True,
                           timeout=120, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"the install check did not run ({type(e).__name__})"]
    lines = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    return lines or ["the install check printed nothing"]


def setup_lines(me):
    owner, page = me.get("owner", {}), me.get("page", {})
    yes = lambda b: "yes" if b else "no"
    return [f"setup ran: {yes(str(owner.get('name', '')).strip())}",
            f"page made: {yes(str(page.get('url', '')).strip())}",
            f"record of changes: {yes((ROOT / '.git').exists())}"]


def make(words, step="", error="", now=None):
    """The report as text, with nothing private in it."""
    me, rep = load(ME), load(REPORT)
    private, phones = private_words(me), phone_patterns(me)
    now = now or dt.datetime.now()
    clean = lambda t: redact(" ".join(str(t).split()), private, phones)
    lines = [SUBJECT, "",
             "What happened, in their words:", clean(words) or "(nothing written)", ""]
    if step.strip():
        lines += [f"Where: {clean(step)}"]
    if error.strip():
        lines += [f"The error: {clean(error)}"]
    lines += [f"Date: {now:%Y-%m-%d %H:%M}",
              f"Computer: {system_line()}",
              f"Python: {platform.python_version()}",
              f"Kit made: {rep.get('made') or 'unknown'}", ""]
    lines += ["Setup:"] + [f"  {l}" for l in setup_lines(me)] + [""]
    lines += ["Tools:"] + [f"  {redact(l, private, phones)}" for l in install_lines()]
    return "\n".join(lines) + "\n"


def save(text, now=None):
    now = now or dt.datetime.now()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"report-{now:%Y%m%d-%H%M%S}.txt"
    path.write_text(text, encoding="utf-8")
    return path


CUT = "(The report was cut to fit an email link. Ask Claude to show the whole report, and paste it here.)"
WORDS_HEAD = "What happened, in their words:"


def fit(to, text, cap=MAIL_CAP):
    """(mailto: link, cut) for the report. When it is too long, their words are shortened first, keeping their start,
    then the tool lines go from the end. Every other line stays, and a line says it was cut."""
    def link(body):
        return (f"mailto:{urllib.parse.quote(to, safe='@')}?subject={urllib.parse.quote(SUBJECT)}"
                f"&body={urllib.parse.quote(body.replace(chr(10), chr(13) + chr(10)), safe='')}")
    if len(link(text)) <= cap:
        return link(text), False
    lines = text.rstrip("\n").split("\n")
    at = lines.index(WORDS_HEAD) + 1 if WORDS_HEAD in lines and lines.index(WORDS_HEAD) + 1 < len(lines) else None
    body = lambda: "\n".join(lines) + "\n\n" + CUT
    if at is not None:
        words = lines[at]
        lo, hi = 0, len(words)
        while lo < hi:  # the longest start of their words that fits, kept to at least 120 characters
            mid = (lo + hi + 1) // 2
            lines[at] = words[:mid].rstrip() + " ..."
            lo, hi = (mid, hi) if len(link(body())) <= cap else (lo, mid - 1)
        lines[at] = words[:max(lo, min(len(words), 120))].rstrip() + " ..."
    while len(link(body())) > cap and len(lines) > (at or 0) + 1:
        lines.pop()
    return link(body()), True


def mail_link(to, text, cap=MAIL_CAP):
    """A mailto: link to to with the report as its body, cut to fit within cap characters, with a line that says so."""
    return fit(to, text, cap)[0]


def open_link(url):
    """Open url in the program the computer picks for it, the mail app for mailto:. Raises OSError when nothing opens."""
    if os.name == "nt":
        os.startfile(url)
        return
    argv = ["open", url] if sys.platform == "darwin" else ["xdg-open", url]
    code = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=20).returncode
    if code:
        raise OSError(f"{argv[0]} ended with exit {code}")


def mail(path):
    """Open a new email with the report in it. Returns the line to say."""
    p = Path(path)
    p = p if p.is_absolute() else ROOT / p
    try:
        p.resolve().relative_to(OUT.resolve())
    except ValueError:
        return "Not opened: a report is a file Claude saved with make."
    if not p.is_file():
        return "Not opened: that report is not there. Make it again."
    to = str(load(REPORT).get("to", "")).strip()
    if not EMAIL.fullmatch(to):
        return ("This kit holds no address for reports. Send the report to the person who gave you this kit: copy the "
                "text into an email or a message.")
    url, cut = fit(to, p.read_text(encoding="utf-8"))
    try:
        open_link(url)
    except (OSError, subprocess.TimeoutExpired):
        return (f"No mail app opened. Copy the report into a new email to {to}, or into a message to the person who "
                "gave you this kit.")
    said = (f"A new email to {to} should now open in your mail app, with the report in it. Read it, then press Send. "
            f"If the app asks you to add an account or to pick an app, close it and copy the report into a new email "
            f"to {to} in the mail you use.")
    if cut:
        said += " The email holds a shortened report: Claude shows the whole one, so you can paste it in."
    return said


def main(argv=None):
    ap = argparse.ArgumentParser(description="A problem report for the person who made this kit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("words")
    m.add_argument("--step", default="")
    m.add_argument("--error", default="")
    s = sub.add_parser("mail")
    s.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "make":
        text = make(a.words, a.step, a.error)
        path = save(text)
        print(text, end="")
        print(f"\nSaved: {path.relative_to(ROOT).as_posix()}")
        return 0
    print(mail(a.file))
    return 0


if __name__ == "__main__":
    sys.exit(main())
