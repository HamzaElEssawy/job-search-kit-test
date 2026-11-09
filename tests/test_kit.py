"""The kit as installed: its config parses, its tracker answers, its setup cards load and its lint runs,
its start step and install check answer, the installer picks the right folders on each system, setup's own
commands need no permission prompt, a Word or OpenDocument CV reads, and the CV analysis check holds.

Runs on a fresh kit and keeps passing after /setup, on macOS, Linux and Windows. A test that needs sh skips
where there is none. It writes nothing outside a temp folder, and it downloads nothing.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"
sys.path.insert(0, str(ROOT / "scripts"))
import install_tools  # noqa: E402

SH = shutil.which("sh")
# What a card may never show the candidate: a path, a file name or a switch key.
TECHNICAL = re.compile(r"\b(?:config|scripts|profile|cv|documents)/|\.(?:toml|py|md|json|sh)\b|"
                       r"\b(?:schedule|values|find|replies|build|actions)\.[a-z_]+\b|\[page\]")


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=120)


def allowed(command, rules):
    """Whether a Bash allow rule of settings.json covers the command, as the permissions docs say Claude Code matches
    them: Bash(x:*) is Bash(x *), which covers x alone and x, a space and anything. Bash(x*) with no space covers
    anything that starts with x. Bash(x) covers x alone."""
    for r in rules:
        m = re.fullmatch(r"Bash\((.*)\)", r)
        if not m:
            continue
        rule = m.group(1)
        if rule.endswith(":*"):
            rule = rule[:-2] + " *"
        if rule.endswith(" *"):
            head = rule[:-2]
            if command == head or command.startswith(head + " "):
                return True
        elif rule.endswith("*"):
            if command.startswith(rule[:-1]):
                return True
        elif command == rule:
            return True
    return False


def layout(home):
    """install_tools.Layout for a fake home, with ProgramData inside it too, so no test writes outside its temp folder,
    even on a Windows PC whose user folder has a space in its name."""
    with mock.patch.dict(os.environ, {"ProgramData": str(Path(home) / "ProgramData")}):
        return install_tools.Layout(home)


def sh_path(p):
    """A path as sh writes it: /c/... in Git Bash on Windows, as it is elsewhere."""
    if shutil.which("cygpath"):
        return subprocess.run(["cygpath", "-u", str(p)], capture_output=True, text=True).stdout.strip()
    return str(p)


class KitTests(unittest.TestCase):
    def test_me_toml_parses_and_has_the_owner_fields(self):
        me = tomllib.loads((ROOT / "config" / "me.toml").read_text(encoding="utf-8"))
        for key in ("name", "first_name", "email", "website", "linkedin", "phones"):
            self.assertIn(key, me["owner"])
        self.assertIn("url", me["page"])
        self.assertTrue(me["cv"]["presets"])

    def test_controls_check_passes(self):
        r = run("scripts/controls.py", "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_values_rulings_are_switches(self):
        r = run("scripts/controls.py", "show", "values")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("gambling", r.stdout)

    def test_tracker_count_runs(self):
        r = run("scripts/tracker.py", "count")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_setup_cards_load_in_plain_words(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import map_controls
            cards = map_controls.setup_cards()
        finally:
            sys.path.pop(0)
        for c in cards:
            for field in ("title", "gives", "note", "where"):
                with self.subTest(card=c["id"], field=field):
                    self.assertIsNone(TECHNICAL.search(c[field]), c[field])
            if not c["job"]:
                with self.subTest(card=c["id"], field="text"):
                    self.assertIsNone(TECHNICAL.search(re.sub(r"https://\S+", "", c["text"])), c["text"])

    def test_every_timer_card_can_be_pressed(self):
        """A timer's card gets the press Make the timer, whose job must fit the action, and whose prompt
        removes the card <job>-task once the task is made."""
        actions = tomllib.loads((ROOT / "config" / "actions.toml").read_text(encoding="utf-8"))["action"]
        make = next(a for a in actions if a["id"] == "make-timer")
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import map_controls
            cards = [c for c in map_controls.setup_cards() if c["job"]]
        finally:
            sys.path.pop(0)
        for c in cards:
            with self.subTest(card=c["id"]):
                self.assertRegex(c["job"], "^(?:" + make["args"]["job"] + ")$")
                self.assertEqual(c["id"], f"{c['job']}-task")
        self.assertIn("{job}-task", make["prompt"])

    def test_the_cv_template_lints_clean(self):
        r = run("scripts/build_cv.py", "--lint", "cv/main_example.tex")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(SH, "no sh on this computer")
    def test_the_start_step_hands_the_tools_to_every_command_and_says_what_comes_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "kit"
            (folder / "config").mkdir(parents=True)
            env_file = Path(tmp) / "env.sh"
            env = dict(os.environ, CLAUDE_PROJECT_DIR=str(folder), CLAUDE_ENV_FILE=str(env_file))
            hook = ["sh", str(ROOT / ".claude" / "hooks" / "start.sh")]
            (folder / "config" / "me.toml").write_text('[owner]\nname = ""\n\n[page]\nurl = ""\n', encoding="utf-8")
            r = subprocess.run(hook, capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Setup has not run", r.stdout)
            self.assertIn("scheduled task", r.stdout)
            # Git Bash on Windows reads the folder as /c/..., which the start step writes
            seen = sh_path(folder)
            self.assertIn(f'. "{seen}/scripts/kit_path.sh"', env_file.read_text(encoding="utf-8"))
            (folder / "config" / "me.toml").write_text('[owner]\nname = "Ada Example"\n\n[page]\nurl = "https://claude.ai/artifact/x"\n', encoding="utf-8")
            r = subprocess.run(hook, capture_output=True, text=True, env=env, timeout=10)
            self.assertIn("session start steps", r.stdout)
            self.assertNotIn("Setup has not run", r.stdout)
            r = subprocess.run(hook, capture_output=True, text=True, env=dict(env, CLAUDE_PROJECT_DIR=str(Path(tmp) / "none")), timeout=10)
            self.assertEqual((r.returncode, r.stdout), (0, ""))

    @unittest.skipUnless(SH, "no sh on this computer")
    def test_kit_path_puts_the_kits_python_and_tex_first(self):
        """The environment's bin (Scripts on Windows), the python3 file on Windows and TinyTeX's folder for this
        system come first, once each, however often the line runs."""
        with tempfile.TemporaryDirectory() as home:
            lay = layout(home)
            tex = lay.tex / "bin" / (lay.platform or "x86_64-linux")
            want = [lay.python.parent] + ([lay.bin] if lay.shim else []) + [tex]
            for d in want:
                d.mkdir(parents=True, exist_ok=True)
            kit_path = (ROOT / "scripts" / "kit_path.sh").as_posix()
            line = '. "$1" && . "$1" && printf "%s\\n%s\\n" "$HOME" "$PATH"'
            env = dict(os.environ, HOME=home, ProgramData=str(Path(home) / "ProgramData"),
                       PATH=os.pathsep.join(dict.fromkeys([os.path.dirname(SH), "/usr/bin", "/bin"])))
            r = subprocess.run(["sh", "-c", line, "sh", kit_path], capture_output=True, text=True, env=env, timeout=10)
            self.assertEqual(r.returncode, 0, r.stderr)
            sh_home, path = r.stdout.splitlines()[:2]
            parts = path.split(":")  # inside sh PATH is split by a colon, on Windows too
            expect = [sh_home.rstrip("/") + "/" + d.relative_to(home).as_posix() for d in want]
            self.assertEqual(parts[:len(expect)], expect)
            for e in expect:
                self.assertEqual(parts.count(e), 1, e)
        # zsh, as Claude Code runs it on a Mac, with no TinyTeX at all: the kit's Python is still first
        if shutil.which("zsh"):
            with tempfile.TemporaryDirectory() as home:
                venv = layout(home).python.parent
                venv.mkdir(parents=True)
                r = subprocess.run(["zsh", "-c", f'. "{ROOT / "scripts" / "kit_path.sh"}" && echo "$PATH"'],
                                   capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"}, timeout=10)
                self.assertEqual((r.returncode, r.stderr), (0, ""))
                self.assertEqual(r.stdout.strip().split(":")[0], str(venv))

    def test_kit_path_names_every_tex_folder_the_installer_knows(self):
        text = (ROOT / "scripts" / "kit_path.sh").read_text(encoding="utf-8")
        for name in install_tools.TEX_PLATFORMS:
            with self.subTest(platform=name):
                self.assertIn(f'"$kit_tex/{name}"', text)
        self.assertNotRegex(re.sub(r"(?m)^#.*$", "", text), r"/\*")  # no wildcard folder: zsh stops on one that matches nothing

    @unittest.skipUnless(SH, "no sh on this computer")
    def test_the_install_check_answers_and_changes_nothing(self):
        r = subprocess.run(["sh", "scripts/install_tools.sh", "check"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        lines = r.stdout.strip().splitlines()
        self.assertTrue(lines[0].startswith(("developer tools:", "git:")), r.stdout)
        for line in ("python:", "tex:"):
            self.assertIn(line, r.stdout)
        self.assertTrue(lines[-1].startswith(("All tools are in.", "Missing:")))

    def test_the_installer_check_on_an_empty_kit_home_says_what_is_missing(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home)
            r = subprocess.run([sys.executable, "scripts/install_tools.py", "check"], cwd=ROOT, capture_output=True,
                               text=True, env=env, timeout=120)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("python: missing", r.stdout)
            last = r.stdout.strip().splitlines()[-1]
            self.assertTrue(last.startswith("Missing: "), last)
            self.assertIn("python", last.split())
            self.assertEqual(list(Path(home).iterdir()), [])  # check changes nothing

    def test_each_system_gets_its_own_folders_and_bundle(self):
        home = Path("/home/ada")
        cases = {
            ("Darwin", "arm64"): ("venv/bin/python3", "uv", None, "TinyTeX-1-darwin.tar.xz", "universal-darwin", "tlmgr"),
            ("Darwin", "x86_64"): ("venv/bin/python3", "uv", None, "TinyTeX-1-darwin.tar.xz", "universal-darwin", "tlmgr"),
            ("Linux", "x86_64"): ("venv/bin/python3", "uv", None, "TinyTeX-1-linux-x86_64.tar.xz", "x86_64-linux", "tlmgr"),
            ("Linux", "aarch64"): ("venv/bin/python3", "uv", None, "TinyTeX-1-linux-arm64.tar.xz", "aarch64-linux", "tlmgr"),
            ("Windows", "AMD64"): ("venv/Scripts/python.exe", "uv.exe", "bin/python3", "TinyTeX.zip", "windows", "tlmgr.bat"),
            ("MINGW64_NT-10.0", "x86_64"): ("venv/Scripts/python.exe", "uv.exe", "bin/python3", "TinyTeX.zip", "windows", "tlmgr.bat"),
        }
        for (name, machine), (python, uv, shim, bundle, plat, tlmgr) in cases.items():
            with self.subTest(system=name, machine=machine), \
                    mock.patch.object(install_tools.platform, "system", return_value=name), \
                    mock.patch.object(install_tools.platform, "machine", return_value=machine), \
                    mock.patch.object(install_tools, "musl", return_value=False):
                lay = install_tools.Layout(home)
                kit = home / ".local" / "share" / "job-search-kit"
                self.assertEqual(lay.kit, kit)
                self.assertEqual(lay.python, kit / python)
                self.assertEqual(lay.uv, kit / "bin" / uv)
                self.assertEqual(lay.shim, kit / shim if shim else None)
                self.assertEqual(lay.tex, kit / "TinyTeX")
                self.assertEqual((lay.bundle, lay.platform), (bundle, plat))
                self.assertEqual(lay.url, install_tools.RELEASES + bundle)
                self.assertEqual(lay.tlmgr(lay.tex / "bin" / plat).name, tlmgr)
                self.assertIn(plat, install_tools.TEX_PLATFORMS)
        with mock.patch.object(install_tools, "system", return_value=("Linux", "riscv64")), \
                mock.patch.object(install_tools, "musl", return_value=False):
            self.assertIsNone(install_tools.Layout(home).url)
        # a Windows user folder TeX cannot take puts TinyTeX in ProgramData, as TinyTeX's own installer does
        with mock.patch.object(install_tools, "system", return_value=("Windows", "AMD64")), \
                mock.patch.dict(os.environ, {"ProgramData": "/data"}):
            self.assertEqual(install_tools.Layout("/Users/Ada Lovelace").tex, Path("/data/job-search-kit/TinyTeX"))
            self.assertEqual(install_tools.Layout("/Users/ada").tex.parent.name, "job-search-kit")

    def fake_bundle(self, folder, kind):
        """A tiny bundle in TinyTeX's own shape: .TinyTeX in the Linux tarball, TinyTeX in the Mac's and in the zip."""
        if kind == "zip":
            path = folder / "TinyTeX.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("TinyTeX/bin/windows/lualatex.exe", "fake")
                z.writestr("TinyTeX/texmf-dist/tex/moderncv.cls", "fake")
            return path, "windows", "lualatex.exe"
        top = ".TinyTeX" if kind == "linux" else "TinyTeX"
        plat = "x86_64-linux" if kind == "linux" else "universal-darwin"
        path = folder / f"TinyTeX-1-{kind}.tar.xz"
        with tarfile.open(path, "w:xz") as t:
            for name, data in ((f"{top}/bin/{plat}/luahbtex", b"#!/bin/sh\n"), (f"{top}/texmf-dist/tex/moderncv.cls", b"x")):
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), 0o755
                t.addfile(info, io.BytesIO(data))
            link = tarfile.TarInfo(f"{top}/bin/{plat}/lualatex")
            link.type, link.linkname = tarfile.SYMTYPE, "luahbtex"
            t.addfile(link)
        return path, plat, "lualatex"

    def test_a_bundle_unpacks_into_the_kits_tinytex(self):
        for kind in ("linux", "darwin", "zip"):
            with self.subTest(bundle=kind), tempfile.TemporaryDirectory() as tmp:
                bundle, plat, prog = self.fake_bundle(Path(tmp), kind)
                lay = layout(Path(tmp) / "home")
                self.assertTrue(install_tools.unpack(bundle, lay))
                self.assertTrue((lay.tex / "bin" / plat / prog).exists() or (lay.tex / "bin" / plat / prog).is_symlink())
                self.assertTrue((lay.tex / "texmf-dist" / "tex" / "moderncv.cls").is_file())
                self.assertEqual([p.name for p in lay.kit.iterdir()], ["TinyTeX"])  # the unpack folder is gone

    def test_an_existing_tinytex_is_never_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, _, _ = self.fake_bundle(Path(tmp), "linux")
            lay = layout(Path(tmp) / "home")
            lay.tex.mkdir(parents=True)
            mine = lay.tex / "mine.txt"
            mine.write_text("kept", encoding="utf-8")
            self.assertFalse(install_tools.unpack(bundle, lay))
            with mock.patch.object(install_tools, "tex_missing", return_value=["moderncv.cls"]), \
                    mock.patch.object(install_tools, "download", side_effect=AssertionError("no download over a TinyTeX")), \
                    mock.patch.object(install_tools, "perl_ok", return_value=True):
                install_tools.install_tex(lay)
            self.assertEqual(mine.read_text(encoding="utf-8"), "kept")
            self.assertEqual(sorted(p.name for p in lay.tex.iterdir()), ["mine.txt"])
            self.assertEqual([p.name for p in lay.kit.iterdir()], ["TinyTeX"])

    def test_the_windows_python3_file_runs_the_kits_python(self):
        with tempfile.TemporaryDirectory() as home, \
                mock.patch.object(install_tools, "system", return_value=("Windows", "AMD64")):
            lay = layout(home)
            self.assertTrue(install_tools.write_shim(lay))
            text = lay.shim.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("#!/bin/sh\n"))
            self.assertIn('exec "$(dirname "$0")/../venv/Scripts/python.exe" "$@"', text)
            self.assertNotIn("\r", text)
            if SH and os.name != "nt":  # a stand-in python.exe that prints its arguments, where sh runs a script by any name
                lay.python.parent.mkdir(parents=True)
                lay.python.write_text('#!/bin/sh\necho "kit python: $*"\n', encoding="utf-8")
                lay.python.chmod(0o755)
                r = subprocess.run(["sh", lay.shim.as_posix(), "scripts/tracker.py", "count"], capture_output=True, text=True, timeout=10)
                self.assertEqual(r.stdout.strip(), "kit python: scripts/tracker.py count", r.stderr)
        with tempfile.TemporaryDirectory() as home, mock.patch.object(install_tools, "system", return_value=("Darwin", "arm64")):
            lay = layout(home)
            self.assertTrue(install_tools.write_shim(lay))
            self.assertFalse(lay.bin.exists())  # no python3 file on a Mac or on Linux

    def test_setup_starts_from_plain_words(self):
        text = (ROOT / ".claude" / "commands" / "setup.md").read_text(encoding="utf-8")
        front = text.split("---", 2)[1]
        self.assertNotIn("disable-model-invocation", front)
        self.assertIn("set me up", front)

    def test_setup_runs_its_own_commands_with_no_prompt(self):
        """Every command setup tells Claude to run is covered by an allow rule of .claude/settings.json, and the same
        on every system: no command of the Mac's alone (textutil, open) is among them."""
        rules = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["allow"]
        text = (ROOT / ".claude" / "commands" / "setup.md").read_text(encoding="utf-8")
        found = re.findall(r"`([^`\n]+)`", text)
        starts = ("python3 scripts/", "sh scripts/", "git ", "xcode-select", "lualatex")
        commands = [c for c in found if c.startswith(starts)]
        self.assertGreater(len(commands), 10)
        for c in commands:
            with self.subTest(command=c):
                self.assertTrue(allowed(c, rules), c)
        self.assertEqual([c for c in found if c.startswith(("textutil", "open "))], [])
        self.assertFalse([r for r in rules if "textutil" in r or r.startswith("Bash(open ")])
        self.assertTrue(allowed("python3 scripts/portable.py open cv/main_example.pdf", rules))

    def test_text_files_keep_lf_line_ends_on_every_system(self):
        # Git for Windows writes CRLF into each file an undo or a checkout touches, unless this file says LF (9 Nov).
        rules = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("* text=auto eol=lf", rules)
        self.assertIn("*.xlsx binary", rules)

    def test_the_settings_keep_one_shell_and_utf8_on_every_system(self):
        env = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["env"]
        self.assertEqual(env.get("PYTHONUTF8"), "1")
        self.assertEqual(env.get("CLAUDE_CODE_USE_POWERSHELL_TOOL"), "0")

    def test_a_word_or_opendocument_cv_reads_with_python_alone(self):
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        o = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
             'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')
        with tempfile.TemporaryDirectory() as tmp:
            docx, odt = Path(tmp) / "cv.docx", Path(tmp) / "cv.odt"
            with zipfile.ZipFile(docx, "w") as z:
                z.writestr("word/document.xml", f'<w:document {w}><w:body><w:p><w:r><w:t>Ada Example</w:t></w:r></w:p>'
                           f'<w:p><w:r><w:t xml:space="preserve">Late deliveries fell </w:t></w:r><w:r><w:t>from 14% to 6%</w:t></w:r>'
                           f'<w:r><w:instrText>HYPERLINK x</w:instrText></w:r></w:p></w:body></w:document>')
                z.writestr("word/header1.xml", f'<w:hdr {w}><w:p><w:r><w:t>ada@example.com</w:t></w:r></w:p></w:hdr>')
            with zipfile.ZipFile(odt, "w") as z:
                z.writestr("content.xml", f'<office:document-content {o}><office:body><office:text><text:h>Ada Example</text:h>'
                           f'<text:p>Cut costs<text:s text:c="2"/>by 9%</text:p></office:text></office:body></office:document-content>')
            r = run("scripts/cv_analysis.py", "text", str(docx))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split("\n")[:3], ["ada@example.com", "Ada Example", "Late deliveries fell from 14% to 6%"])
            self.assertNotIn("HYPERLINK", r.stdout)
            r = run("scripts/cv_analysis.py", "text", str(odt))
            self.assertEqual(r.stdout.split("\n")[:2], ["Ada Example", "Cut costs  by 9%"], r.stderr)
            if not shutil.which("textutil"):
                (Path(tmp) / "cv.doc").write_bytes(b"old")
                r = run("scripts/cv_analysis.py", "text", str(Path(tmp) / "cv.doc"))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("Save the CV as a PDF", r.stdout + r.stderr)

    def test_the_start_step_is_wired(self):
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        hooks = settings["hooks"]["SessionStart"]
        self.assertTrue(any(h.get("matcher") == "startup" and "start.sh" in h["hooks"][0]["command"] for h in hooks))

    def test_the_cv_analysis_check_holds_on_the_sample_and_catches_a_changed_number(self):
        r = run("scripts/cv_analysis.py", "check", str(DATA / "sample_cv_analysis.md"), str(DATA / "sample_cv.md"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("OK: "))
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.md"
            bad.write_text((DATA / "sample_cv_analysis.md").read_text(encoding="utf-8").replace("14% to 6%", "14% to 4%"), encoding="utf-8")
            r = run("scripts/cv_analysis.py", "check", str(bad), str(DATA / "sample_cv.md"))
            self.assertEqual(r.returncode, 1)
            self.assertIn("a quote the CV does not hold", r.stdout)
            sample = (DATA / "sample_cv_analysis.md").read_text(encoding="utf-8")
            # a changed figure in its own words fails, even where the CV writes that number in another line
            bad.write_text(sample.replace("late deliveries fell from 14% to 6%.", "late deliveries fell from 14% to 3%."), encoding="utf-8")
            r = run("scripts/cv_analysis.py", "check", str(bad), str(DATA / "sample_cv.md"))
            self.assertIn("the number 3 is in no quote on its line", r.stdout)
            # "Lanes 1 and 2", an aligned table rule, curly marks and the candidate's own words in part 7 all pass
            fine = (sample.replace("- **Why second:** a clear", "- **Why second:** Lanes 1 and 2 share a clear")
                    .replace("|---|---|---|", "|:---|:---|:---|")
                    .replace('(CV: "Late deliveries fell from 14% to 6% in 9 months")', "(CV: \u201cLate deliveries fell from 14% to 6% in 9 months\u201d)")
                    .replace("Nothing yet.", '2026-11-05: "I\'m passionate about logistics; retail - not so much."'))
            self.assertNotEqual(fine, sample)
            bad.write_text(fine, encoding="utf-8")
            r = run("scripts/cv_analysis.py", "check", str(bad), str(DATA / "sample_cv.md"))
            self.assertEqual(r.returncode, 0, r.stdout)
            guide = Path(tmp) / "guide.md"
            text = (DATA / "sample_cv_analysis.md").read_text(encoding="utf-8").replace("Made by: setup", "Made by: guide")
            guide.write_text(text, encoding="utf-8")
            r = run("scripts/cv_analysis.py", "check", str(guide), str(DATA / "sample_cv.md"))
            self.assertIn("must end with ## The CV as read", r.stdout)
            guide.write_text(text + "\n## The CV as read\n\n" + (DATA / "sample_cv.md").read_text(encoding="utf-8"), encoding="utf-8")
            r = run("scripts/cv_analysis.py", "check", str(guide), str(DATA / "sample_cv.md"))
            self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
