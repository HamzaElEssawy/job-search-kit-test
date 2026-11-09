#!/usr/bin/env python3
"""The tools this folder needs, installed in the home folder with no admin password, no change to PATH and no
change to any shell file. scripts/install_tools.sh starts it with uv's own Python 3.12, after it gets uv.

  sh scripts/install_tools.sh check     say what is there and what is missing, change nothing. Exit 1 when something is missing.
  sh scripts/install_tools.sh           install what is missing, then check

Running it again is safe: it skips whatever is there already. It uses the standard library only, and every
download goes through urllib, so it needs neither curl nor wget.

Where things go, the same on macOS, Linux and Windows, all in the home folder (the user folder on Windows):
  KIT_HOME                         .local/share/job-search-kit
  uv, the installer for Python     KIT_HOME/bin, put there by scripts/install_tools.sh
  Python 3.12                      KIT_HOME/python, where uv keeps it
  the kit's Python environment     KIT_HOME/venv, with openpyxl (the tracker) and, where pdftotext is missing,
                                   PyMuPDF (reads the text of a PDF). Its Python is venv/bin/python3, or
                                   venv/Scripts/python.exe on Windows.
  python3 on Windows               KIT_HOME/bin/python3, a short sh file for Git Bash that runs the environment's
                                   Python, so every command says python3 on all three systems
  TeX for the CV and the letters   KIT_HOME/TinyTeX, the prebuilt TinyTeX bundle unpacked with tarfile or zipfile,
                                   unless a TeX on PATH holds every file the CV and the letters need. On Windows, a
                                   user folder whose path has a space or a letter outside plain ASCII puts it in
                                   ProgramData/job-search-kit/TinyTeX instead, as TinyTeX's own installer does.
About 180 MB to download and half a gigabyte on disk, TinyTeX the largest. On Windows the one TinyTeX bundle that
is a zip is the larger one, so it is about 350 MB to download and 700 MB on disk (687 MB measured on Windows 11, 9 Nov).
No download cache is kept.

TeX is unpacked in a new folder beside its home and moved into place only once it is whole, so a folder that is
there already is never removed or written over. After the unpack it runs what TinyTeX's own installers run, except
anything that changes PATH or removes a folder: on Linux tlmgr option sys_bin (set to KIT_HOME/bin), then tlmgr
postaction install script xetex. Then it adds TEX_PACKAGES with that TinyTeX's tlmgr (tlmgr.bat on Windows). On
Linux tlmgr needs perl, and check says so when it is missing.

scripts/kit_path.sh puts these folders first on PATH. The start step (.claude/hooks/start.sh) hands it to every
command a session runs. On a Mac nothing here runs /usr/bin/python3, git, make or clang, since each of those opens
the developer tools box before they are in. The Mac's box is checked only with xcode-select -p.
"""
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile
from pathlib import Path

# Every TeX package the CV (lualatex, moderncv) and the letters (xelatex, cover.cls) need beyond TinyTeX's base,
# found one missing file at a time on a fresh TinyTeX on 5 Nov 2026. Their own needs come with them.
TEX_PACKAGES = ["moderncv", "fontawesome6", "luatexbase", "pgf", "import", "needspace", "titlesec", "textpos",
                "xltxtra", "realscripts", "cite"]
TEX_FILES = ["moderncv.cls", "fontawesome6.sty", "luatexbase.sty", "tikz.sty", "import.sty", "needspace.sty",
             "titlesec.sty", "textpos.sty", "xltxtra.sty", "realscripts.sty", "cite.sty"]
# The folders TinyTeX keeps its programs in, one per system. kit_path.sh lists the same ones.
TEX_PLATFORMS = ["universal-darwin", "x86_64-darwin", "x86_64-linux", "aarch64-linux", "x86_64-linuxmusl", "windows"]
RELEASES = "https://github.com/rstudio/tinytex-releases/releases/download/daily/"
# The ca files a Python without its own may need for a download: macOS, Debian and Ubuntu, Fedora.
CA_FILES = ["/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"]


def system():
    """(the system, the machine) as platform names them: Darwin, Linux or Windows, and arm64, x86_64 or AMD64.
    A Python built for Git Bash says MINGW or MSYS, which is Windows here. Tests patch this one check."""
    name = platform.system()
    if name.upper().startswith(("MINGW", "MSYS", "CYGWIN")):
        name = "Windows"
    return name, platform.machine()


def musl():
    """True on a Linux whose C library is musl, such as Alpine."""
    return any(Path("/lib").glob("ld-musl-*")) or any(Path("/lib").glob("libc.musl-*"))


class Layout:
    """Where each tool goes on this system, and which TinyTeX bundle fits it."""

    def __init__(self, home=None):
        name, machine = system()
        machine = machine.lower()
        self.system = name
        self.mac, self.windows, self.linux = name == "Darwin", name == "Windows", name == "Linux"
        home = Path(home) if home else Path.home()
        self.kit = home / ".local" / "share" / "job-search-kit"
        self.bin = self.kit / "bin"
        self.uv = self.bin / ("uv.exe" if self.windows else "uv")
        self.venv = self.kit / "venv"
        self.python = self.venv / ("Scripts/python.exe" if self.windows else "bin/python3")
        self.shim = self.bin / "python3" if self.windows else None
        self.tex = self.kit / "TinyTeX"
        if self.windows and not re.fullmatch(r"[!-~]+", str(self.kit)):
            data = os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA")
            if data:
                self.tex = Path(data) / "job-search-kit" / "TinyTeX"
        self.bundle, self.platform, self.mb = None, None, 0
        if self.mac:
            self.bundle, self.platform, self.mb = "TinyTeX-1-darwin.tar.xz", "universal-darwin", 65
        elif self.windows:
            self.bundle, self.platform, self.mb = "TinyTeX.zip", "windows", 240
        elif self.linux and machine in ("x86_64", "amd64"):
            if musl():
                self.bundle, self.platform, self.mb = "TinyTeX-1-linuxmusl-x86_64.tar.xz", "x86_64-linuxmusl", 55
            else:
                self.bundle, self.platform, self.mb = "TinyTeX-1-linux-x86_64.tar.xz", "x86_64-linux", 52
        elif self.linux and machine in ("aarch64", "arm64") and not musl():
            self.bundle, self.platform, self.mb = "TinyTeX-1-linux-arm64.tar.xz", "aarch64-linux", 52
        self.url = RELEASES + self.bundle if self.bundle else None

    def tlmgr(self, folder):
        return folder / ("tlmgr.bat" if self.windows else "tlmgr")


def say(line):
    print(line, flush=True)


def run(cmd, **kw):
    """The finished process, or None when the program is not there."""
    try:
        return subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                              encoding=kw.pop("encoding", "utf-8"), errors=kw.pop("errors", "replace"), **kw)
    except OSError:
        return None


def ok(cmd, **kw):
    r = run(cmd, **kw)
    return r is not None and r.returncode == 0


def record_line(lay):
    """(the line on the record of changes, what is missing or ""). On a Mac git comes with the developer tools,
    checked only with xcode-select -p, since git itself would open their box."""
    if lay.mac:
        if ok(["xcode-select", "-p"]):
            return "developer tools: yes, so git works", ""
        return "developer tools: missing. Git needs them. xcode-select --install opens the Mac's box", "developer-tools"
    if shutil.which("git"):
        return "git: yes", ""
    if lay.windows:
        return "git: missing. Git for Windows brings it, from https://git-scm.com/download/win", "git"
    return "git: missing. It comes from the package manager, for example sudo apt install git, which asks for the password once", "git"


def tex_bin(lay):
    """The folder of the lualatex this kit uses: the kit's TinyTeX first, then any on PATH. None when there is none."""
    bins = lay.tex / "bin"
    if bins.is_dir():
        for d in sorted(bins.iterdir()):
            if d.is_dir() and shutil.which("lualatex", path=str(d)):
                return d
    found = shutil.which("lualatex")
    return Path(found).parent if found else None


def tex_missing(lay):
    """The TeX files the folder's TeX lacks, by name, and xelatex when it is not there. Empty when it has them all."""
    b = tex_bin(lay)
    if b is None:
        return TEX_FILES + ["xelatex"]
    kpse = shutil.which("kpsewhich", path=str(b))
    r = run([kpse, *TEX_FILES], timeout=120) if kpse else None
    found = {Path(line.strip()).name for line in (r.stdout.splitlines() if r else []) if line.strip()}
    out = [f for f in TEX_FILES if f not in found]
    if not shutil.which("xelatex", path=str(b)):
        out.append("xelatex")
    return out


def perl_ok():
    """True when perl and its File::Find are there, which tlmgr needs on Linux, as TinyTeX's installer checks."""
    return ok(["perl", "-mFile::Find", "-e", "1"], timeout=30)


def check(lay):
    """Print what is there and what is missing. Returns 0 when all is in, 1 otherwise. Changes nothing."""
    missing = []
    line, gone = record_line(lay)
    say(line)
    if gone:
        missing.append(gone)
    r = run([lay.python, "-c", "import platform; print(platform.python_version())"], timeout=60) if lay.python.exists() else None
    if r is not None and r.returncode == 0:
        say(f"python: {r.stdout.strip()} in the kit's environment")
        if lay.shim and not lay.shim.exists():
            say("python3 command: missing. The install writes it")
            missing.append("python3-command")
        if ok([lay.python, "-c", "import openpyxl"], timeout=60):
            say("tracker library: yes")
        else:
            say("tracker library: missing")
            missing.append("openpyxl")
        if shutil.which("pdftotext"):
            say("pdf reader: pdftotext")
        elif ok([lay.python, "-c", "import pymupdf"], timeout=60):
            say("pdf reader: PyMuPDF")
        else:
            say("pdf reader: missing")
            missing.append("pdf-reader")
    else:
        say("python: missing")
        missing.append("python")
    left = tex_missing(lay)
    if not left:
        say(f"tex: yes, in {tex_bin(lay)}")
    else:
        say(f"tex: missing {' '.join(left)}")
        missing.append("tex")
        if lay.linux and not perl_ok():
            say("perl: missing. TeX's package manager needs it. On Ubuntu or Debian: sudo apt install perl")
            missing.append("perl")
        if not lay.bundle and not tex_bin(lay):
            say(f"tex: TinyTeX has no prebuilt bundle for this computer ({lay.system} {platform.machine()})")
    if not missing:
        say("All tools are in.")
        return 0
    say("Missing: " + " ".join(missing))
    return 1


def ssl_context():
    """The default context, with a system ca file when this Python found none of its own."""
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats().get("x509_ca"):
        for f in CA_FILES:
            if Path(f).is_file():
                ctx.load_verify_locations(f)
                break
    return ctx


def download(url, dest, tries=3):
    """Fetch url into dest with urllib. True once it is whole. A try that fails waits a little and tries again."""
    for n in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120, context=ssl_context()) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            return True
        except OSError as e:  # URLError, a timeout and a dropped connection are all OSError
            say(f"  download try {n + 1} failed: {e}")
            time.sleep(5 * (n + 1))
    return False


def unpack(bundle, lay):
    """Unpack a TinyTeX bundle into lay.tex. It goes into a new folder beside it first, and is moved into place only
    when whole and only when lay.tex is not there, so an existing folder is never removed or written over.
    Returns True when lay.tex now holds the bundle."""
    if lay.tex.exists():
        return False
    lay.tex.parent.mkdir(parents=True, exist_ok=True)
    work = lay.tex.parent / f".TinyTeX-unpack-{os.getpid()}"
    work.mkdir()
    try:
        if zipfile.is_zipfile(bundle):  # by its content, since the download's own name ends in .part
            with zipfile.ZipFile(bundle) as z:
                z.extractall(work)
        else:
            with tarfile.open(bundle) as t:
                if hasattr(tarfile, "data_filter"):
                    t.extractall(work, filter="data")  # no path outside work, no link out of it
                else:
                    t.extractall(work)
        tops = [d for d in work.iterdir() if d.is_dir() and d.name in ("TinyTeX", ".TinyTeX") and (d / "bin").is_dir()]
        if len(tops) != 1 or lay.tex.exists():
            return False
        os.rename(tops[0], lay.tex)  # one rename on the same disk, so the folder appears whole
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)  # only the new folder this run made


def write_shim(lay):
    """On Windows, KIT_HOME/bin/python3: a sh file Git Bash runs, which hands every argument to the environment's
    python.exe. Rewritten only when its text changed. Returns True when the file is there."""
    if not lay.shim:
        return True
    text = ("#!/bin/sh\n"
            "# python3 for Git Bash on Windows: the job search kit's own Python. Written by scripts/install_tools.py.\n"
            'exec "$(dirname "$0")/../venv/Scripts/python.exe" "$@"\n')
    lay.bin.mkdir(parents=True, exist_ok=True)
    if not lay.shim.exists() or lay.shim.read_text(encoding="utf-8") != text:
        lay.shim.write_text(text, encoding="utf-8", newline="\n")
    lay.shim.chmod(0o755)
    return True


def uv_path(lay):
    """The uv that started this run (uv names itself in UV), or the kit's own. None when neither is there."""
    for p in (os.environ.get("UV"), lay.uv):
        if p and Path(p).is_file():
            return Path(p)
    return None


def install_python(lay, uv):
    """The kit's environment and its libraries. True when nothing failed."""
    good = True
    env = dict(os.environ, UV_NO_CACHE="1")
    if not lay.python.exists():
        if lay.venv.exists():  # an environment without its Python is kept aside, never removed
            lay.venv.rename(lay.venv.with_name(f"venv.broken-{int(time.time())}"))
        say("Making the kit's Python environment.")
        good = ok([uv, "venv", "--quiet", "--python", sys.executable, lay.venv], env=env, timeout=600) and lay.python.exists()
    if not lay.python.exists():
        say("The kit's Python environment did not come out right.")
        return False
    write_shim(lay)
    libs = []
    if not ok([lay.python, "-c", "import openpyxl"], timeout=60):
        libs.append("openpyxl")
    if not shutil.which("pdftotext") and not ok([lay.python, "-c", "import pymupdf"], timeout=60):
        libs.append("pymupdf")
    if libs:
        say(f"Installing the Python libraries: {' '.join(libs)}" + (" (PyMuPDF is about 70 MB)." if "pymupdf" in libs else "."))
        # --only-binary: PyMuPDF 2 ships no build for Intel Macs or Windows on ARM, so uv takes the newest one that
        # has a build there instead of compiling it, which would need the developer tools.
        good = ok([uv, "pip", "install", "--quiet", "--python", lay.python, "--only-binary", "pymupdf", *libs],
                  env=env, timeout=1800) and good
    return good


def install_tex(lay):
    """TinyTeX in lay.tex and the packages the CV and the letters need. True when nothing failed."""
    if not tex_missing(lay):
        return True
    good = True
    if not lay.tex.exists():
        if not lay.url:
            say(f"TinyTeX has no prebuilt bundle for this computer ({lay.system} {platform.machine()}), so TeX is not in.")
            return False
        say(f"Installing TinyTeX, the TeX for the CV and the letters (about {lay.mb} MB).")
        lay.tex.parent.mkdir(parents=True, exist_ok=True)
        bundle = lay.tex.parent / f".{lay.bundle}.part-{os.getpid()}"
        try:
            if not download(lay.url, bundle):
                say("TinyTeX did not download. Run this again once the internet connection works.")
                return False
            fresh = unpack(bundle, lay)
        finally:
            bundle.unlink(missing_ok=True)
        if fresh:
            folder = lay.tex / "bin" / lay.platform
            tlmgr = lay.tlmgr(folder)
            # What TinyTeX's installers run after the unpack, without tlmgr path add, which would change PATH.
            if lay.linux:
                ok([tlmgr, "option", "sys_bin", lay.bin], timeout=300)
            ok([tlmgr, "postaction", "install", "script", "xetex"], timeout=600)
    if lay.linux and not perl_ok():
        say("TeX's package manager needs perl, which is missing. On Ubuntu or Debian: sudo apt install perl")
        return False
    bins = lay.tex / "bin"
    folders = [d for d in sorted(bins.iterdir()) if d.is_dir()] if bins.is_dir() else []
    for d in folders:
        tlmgr = lay.tlmgr(d)
        if tlmgr.is_file():
            say("Adding the TeX packages for the CV and the letters (about 5 MB).")
            ok([tlmgr, "update", "--self"], timeout=1800)
            good = ok([tlmgr, "install", *TEX_PACKAGES], timeout=3600) and good
    return good


def install(lay):
    """Install what is missing. True when nothing failed."""
    lay.kit.mkdir(parents=True, exist_ok=True)
    uv = uv_path(lay)
    good = True
    if uv:
        good = install_python(lay, uv)
    else:
        say("uv is not in, so Python is not in yet. scripts/install_tools.sh gets it first.")
        good = False
    return install_tex(lay) and good


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    lay = Layout()
    if argv == ["check"]:
        return check(lay)
    if argv:
        say("Use: sh scripts/install_tools.sh [check]")
        return 2
    install(lay)
    return check(lay)


if __name__ == "__main__":
    sys.exit(main())
