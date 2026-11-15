"""Tests for scripts/portable.py, where every OS difference of the engine lives.

The Windows branches run on any OS: the tests patch portable.WINDOWS and the parts portable.py reads
(msvcrt, its kernel32 calls, os.startfile, subprocess), never the OS itself. No file is opened in a viewer.
The static checks read every script in scripts/ for what breaks on Windows.

Run with: python3 -m unittest tests.test_portable
"""

import ast
import datetime as dt
import errno
import io
import ntpath
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import portable  # noqa: E402

POSIX = os.name == "posix"


def scripts():
    return sorted(SCRIPTS.glob("*.py"))


class FakeMsvcrt(types.ModuleType):
    """msvcrt.locking as Windows does it: one byte from where the file is, held by one handle at a time."""
    LK_UNLCK, LK_LOCK, LK_NBLCK = 0, 1, 2

    def __init__(self, held=(), fail=0):
        super().__init__("msvcrt")
        self.calls, self.held, self.fail = [], set(held), fail

    def locking(self, fd, mode, n):
        pos = os.lseek(fd, 0, os.SEEK_CUR)
        self.calls.append((mode, n, pos))
        if self.fail:
            self.fail -= 1
            raise OSError(errno.EACCES, "Permission denied")
        if mode == self.LK_UNLCK:
            if pos not in self.held:
                raise OSError(errno.EACCES, "Permission denied")
            self.held.discard(pos)
        elif pos in self.held:
            raise OSError(errno.EACCES, "Permission denied")
        else:
            self.held.add(pos)


class Kernel32:
    """The kernel32 calls portable.py makes, answering for a list of (pid, parent, exit code)."""

    def __init__(self, procs=(), denied=(), snapshot=7):
        self.procs, self.denied, self.snapshot, self.closed, self.error = list(procs), set(denied), snapshot, [], 0
        self.at = 0

    def OpenProcess(self, access, inherit, pid):
        if pid in self.denied:
            self.error = 5
            return None
        for p, _, _ in self.procs:
            if p == pid:
                return 1000 + pid
        self.error = 87
        return None

    def GetExitCodeProcess(self, h, ref):
        ref._obj.value = next(code for p, _, code in self.procs if 1000 + p == h)
        return 1

    def CreateToolhelp32Snapshot(self, flags, pid):
        self.at = 0
        return self.snapshot

    def _fill(self, ref):
        if self.at >= len(self.procs):
            return 0
        ref._obj.th32ProcessID, ref._obj.th32ParentProcessID, _ = self.procs[self.at]
        self.at += 1
        return 1

    def Process32FirstW(self, snap, ref):
        return self._fill(ref)

    def Process32NextW(self, snap, ref):
        return self._fill(ref)

    def CloseHandle(self, h):
        self.closed.append(h)
        return 1


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name).resolve()
        self.addCleanup(self.tmp.cleanup)

    def windows(self, **parts):
        patches = [mock.patch.object(portable, "WINDOWS", True), mock.patch.object(portable, "MAC", False)]
        patches += [mock.patch.object(portable, k, v) for k, v in parts.items()]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)


class LockHereTests(Case):
    @unittest.skipUnless(POSIX, "flock is the macOS and Linux lock")
    def test_a_taken_lock_refuses_a_second_handle_until_it_is_given_back(self):
        p = self.dir / "x.lock"
        with open(p, "a", encoding="utf-8") as a, open(p, "a", encoding="utf-8") as b:
            portable.lock(a)
            with self.assertRaises(BlockingIOError):
                portable.lock(b, block=False)
            portable.unlock(a)
            portable.lock(b, block=False)
            portable.unlock(b)

    @unittest.skipUnless(POSIX, "Windows has no shared lock")
    def test_shared_locks_sit_together_and_keep_an_exclusive_one_out(self):
        p = self.dir / "x.lock"
        fds = [os.open(p, os.O_RDWR | os.O_CREAT, 0o644) for _ in range(3)]
        try:
            portable.lock(fds[0], exclusive=False)
            portable.lock(fds[1], exclusive=False, block=False)
            with self.assertRaises(BlockingIOError):
                portable.lock(fds[2], block=False)
        finally:
            for fd in fds:
                os.close(fd)

    def test_a_closed_handle_gives_its_lock_back(self):
        p = self.dir / "x.lock"
        with open(p, "a", encoding="utf-8") as a:
            portable.lock(a)
            portable.unlock(a)
        with open(p, "a", encoding="utf-8") as b:
            portable.lock(b, block=False)
            portable.unlock(b)


class LockWindowsTests(Case):
    def setUp(self):
        super().setUp()
        self.fake = FakeMsvcrt()
        patch = mock.patch.dict(sys.modules, {"msvcrt": self.fake})
        patch.start()
        self.addCleanup(patch.stop)
        self.windows()
        self.f = open(self.dir / "x.lock", "a+", encoding="utf-8")
        self.addCleanup(self.f.close)

    def test_it_locks_the_first_byte_and_puts_the_position_back(self):
        self.f.write("abcdef")
        self.f.flush()
        os.lseek(self.f.fileno(), 3, os.SEEK_SET)
        portable.lock(self.f)
        self.assertEqual(self.fake.calls, [(FakeMsvcrt.LK_NBLCK, 1, 0)])
        self.assertEqual(os.lseek(self.f.fileno(), 0, os.SEEK_CUR), 3)
        portable.unlock(self.f)
        self.assertEqual(self.fake.calls[-1], (FakeMsvcrt.LK_UNLCK, 1, 0))
        self.assertEqual(os.lseek(self.f.fileno(), 0, os.SEEK_CUR), 3)

    def test_a_file_descriptor_works_too(self):
        portable.lock(self.f.fileno())
        portable.unlock(self.f.fileno())
        self.assertEqual([c[0] for c in self.fake.calls], [FakeMsvcrt.LK_NBLCK, FakeMsvcrt.LK_UNLCK])

    def test_a_taken_lock_without_block_raises_blocking_io_error(self):
        self.fake.held.add(0)
        with self.assertRaises(BlockingIOError):
            portable.lock(self.f, block=False)

    def test_a_blocking_lock_waits_until_the_byte_is_free(self):
        self.fake.fail = 3
        with mock.patch.object(portable.time, "sleep") as slept:
            portable.lock(self.f)
        self.assertEqual(slept.call_count, 3)
        self.assertEqual(self.fake.held, {0})

    def test_a_shared_lock_is_an_exclusive_one(self):
        portable.lock(self.f, exclusive=False)
        self.assertEqual(self.fake.calls, [(FakeMsvcrt.LK_NBLCK, 1, 0)])

    def test_another_error_is_raised_as_it_is(self):
        self.fake.locking = mock.Mock(side_effect=OSError(errno.EBADF, "Bad file descriptor"))
        with self.assertRaises(OSError) as e:
            portable.lock(self.f, block=False)
        self.assertNotIsInstance(e.exception, BlockingIOError)
        self.assertEqual(e.exception.errno, errno.EBADF)

    def test_unlock_of_a_file_with_no_lock_is_quiet_as_flock_is(self):
        portable.unlock(self.f)


class ProcessTests(Case):
    def test_this_process_runs_and_an_ended_one_does_not(self):
        self.assertTrue(portable.pid_alive(os.getpid()))
        p = subprocess.Popen([sys.executable, "-c", ""])
        p.wait()
        self.assertFalse(portable.pid_alive(p.pid))

    @unittest.skipUnless(POSIX, "ps is the macOS and Linux reader")
    def test_parent_and_start_read_from_ps(self):
        self.assertEqual(portable.parent_pid(os.getpid()), os.getppid())
        self.assertRegex(portable.started(os.getpid()) or "", r"\d{2}:\d{2}:\d{2} \d{4}$")
        self.assertIsNone(portable.parent_pid(2 ** 22 + 12345))
        self.assertIsNone(portable.started(2 ** 22 + 12345))

    def test_windows_alive_asks_for_the_exit_code(self):
        k = Kernel32(procs=[(10, 1, 259), (11, 1, 0)], denied={12})
        self.windows(_kernel32=lambda: k, _last_error=lambda: k.error)
        self.assertTrue(portable.pid_alive(10))
        self.assertFalse(portable.pid_alive(11))
        self.assertTrue(portable.pid_alive(12))  # another user's process still runs
        self.assertFalse(portable.pid_alive(13))
        self.assertEqual(k.closed, [1010, 1011])

    def test_windows_never_sends_a_signal(self):
        k = Kernel32(procs=[(10, 1, 259)])
        self.windows(_kernel32=lambda: k, _last_error=lambda: k.error)
        with mock.patch.object(portable.os, "kill", side_effect=AssertionError("os.kill on Windows sends Ctrl+C")):
            self.assertTrue(portable.pid_alive(10))

    def test_windows_parent_comes_from_the_process_snapshot(self):
        k = Kernel32(procs=[(4, 0, 259), (10, 4, 259), (20, 10, 259)])
        self.windows(_kernel32=lambda: k)
        self.assertEqual(portable.parent_pid(20), 10)
        self.assertIsNone(portable.parent_pid(99))
        self.assertEqual(k.closed, [7, 7])
        k.snapshot = None
        self.assertIsNone(portable.parent_pid(20))

    def test_windows_start_is_unknown(self):
        self.windows()
        with mock.patch.object(portable.subprocess, "run", side_effect=AssertionError("no ps on Windows")):
            self.assertIsNone(portable.started(os.getpid()))

    def test_windows_kill_stops_the_tree_with_taskkill(self):
        self.windows()
        p = mock.Mock(pid=123)
        with mock.patch.object(portable.subprocess, "run") as run:
            portable.kill_tree(p)
        self.assertEqual(run.call_args.args[0], ["taskkill", "/F", "/T", "/PID", "123"])
        self.assertNotIn("shell", run.call_args.kwargs)
        p.kill.assert_called_once()

    @unittest.skipUnless(POSIX, "process groups are macOS and Linux")
    def test_kill_stops_the_whole_group(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], start_new_session=True)
        portable.kill_tree(p)
        self.assertEqual(p.wait(timeout=5), -9)


# A command that starts a sleeping grandchild, writes its pid, then sleeps itself: as control_page.py checks starts the
# unittest run of the whole suite, which outlived a press stopped at its limit until 13 Nov.
GRANDCHILD = ("import subprocess, sys, time\n"
              "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
              "open(sys.argv[1], 'w', encoding='utf-8').write(str(g.pid))\n"
              "time.sleep(60)\n")


class LimitedRunTests(Case):
    """run_limited: a command with a time limit, ended with every process it started."""

    def test_a_command_inside_its_limit_gives_its_output_and_code(self):
        r = portable.run_limited([sys.executable, "-c", "import sys; print('ok'); print('err', file=sys.stderr); sys.exit(3)"],
                                 timeout=30, cwd=self.dir)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (3, "ok\n", "err\n"))

    def test_it_runs_in_the_folder_it_is_given(self):
        r = portable.run_limited([sys.executable, "-c", "import os; print(os.getcwd())"], timeout=30, cwd=self.dir)
        self.assertTrue(portable.same_path(r.stdout.strip(), self.dir))

    @unittest.skipUnless(POSIX, "process groups are macOS and Linux")
    def test_at_its_limit_the_grandchild_ends_too(self):
        pid_file = self.dir / "grandchild.pid"
        t = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            portable.run_limited([sys.executable, "-c", GRANDCHILD, str(pid_file)], timeout=3, cwd=self.dir)
        self.assertLess(time.monotonic() - t, 20)  # it reports the limit at once, it never waits on the grandchild
        g = int(pid_file.read_text(encoding="utf-8"))
        end = time.monotonic() + 5  # the grandchild's new parent reaps it
        while portable.pid_alive(g) and time.monotonic() < end:
            time.sleep(0.1)
        self.assertFalse(portable.pid_alive(g), "the grandchild still runs after the limit")

    def test_windows_ends_the_tree_with_taskkill(self):
        self.windows()
        p = mock.Mock(pid=321)
        p.communicate.side_effect = [subprocess.TimeoutExpired("x", 1), ("", "")]
        with mock.patch.object(portable.subprocess, "Popen", return_value=p) as popen, \
                mock.patch.object(portable.subprocess, "run") as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                portable.run_limited(["x"], timeout=1)
        self.assertEqual(popen.call_args.kwargs["creationflags"], portable.NEW_GROUP)
        self.assertNotIn("start_new_session", popen.call_args.kwargs)
        self.assertEqual(run.call_args.args[0], ["taskkill", "/F", "/T", "/PID", "321"])


class DayAndPathTests(Case):
    def test_day_has_no_zero_before_it(self):
        self.assertEqual(portable.day(dt.date(2026, 11, 5)), "5 Nov")
        self.assertEqual(portable.day(dt.date(2026, 10, 28)), "28 Oct")

    def test_same_path_follows_links(self):
        real = self.dir / "repo"
        real.mkdir()
        link = self.dir / "link"
        try:
            link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this account cannot make a link")
        self.assertTrue(portable.same_path(str(link), real))
        self.assertTrue(portable.same_path(str(real) + os.sep, real))
        self.assertFalse(portable.same_path(self.dir / "other", real))
        self.assertFalse(portable.same_path(None, real))

    def test_same_path_drops_case_and_slashes_where_the_os_does(self):
        with mock.patch.object(portable.os.path, "normcase", ntpath.normcase):
            self.assertTrue(portable.same_path("/Users/Them/Repo", "/users/them/repo"))
        self.assertFalse(portable.same_path("/x/one", "/x/two"))


class ReplaceTests(Case):
    def test_here_it_is_os_replace(self):
        a, b = self.dir / "a", self.dir / "b"
        a.write_text("new", encoding="utf-8")
        b.write_text("old", encoding="utf-8")
        with mock.patch.object(portable, "WINDOWS", False):
            portable.replace(a, b)
        self.assertEqual(b.read_text(encoding="utf-8"), "new")
        self.assertFalse(a.exists())

    def test_windows_tries_again_while_excel_holds_the_file(self):
        self.windows()
        real = os.replace
        tries = []

        def held_twice(src, dst):
            tries.append(src)
            if len(tries) < 3:
                raise PermissionError(errno.EACCES, "Access is denied", str(dst))
            real(src, dst)

        a, b = self.dir / "a", self.dir / "b"
        a.write_text("new", encoding="utf-8")
        with mock.patch.object(portable.os, "replace", held_twice), mock.patch.object(portable.time, "sleep"):
            portable.replace(a, b)
        self.assertEqual((len(tries), b.read_text(encoding="utf-8")), (3, "new"))

    def test_windows_gives_up_with_busy(self):
        self.windows()
        refuse = mock.Mock(side_effect=PermissionError(errno.EACCES, "Access is denied"))
        with mock.patch.object(portable.os, "replace", refuse), mock.patch.object(portable.time, "sleep") as slept:
            with self.assertRaises(portable.Busy):
                portable.replace("a", "b")
        self.assertEqual(refuse.call_count, portable.REPLACE_TRIES)
        self.assertAlmostEqual(slept.call_count * portable.REPLACE_STEP_S, 2.0, delta=0.3)

    def test_the_tracker_says_close_excel_and_leaves_no_temp_file(self):
        import tracker
        from openpyxl import Workbook
        xlsx = self.dir / "t.xlsx"
        Workbook().save(xlsx)
        before = xlsx.read_bytes()
        self.windows()
        refuse = mock.Mock(side_effect=PermissionError(errno.EACCES, "Access is denied"))
        with mock.patch.object(tracker, "XLSX", xlsx), mock.patch.object(portable.os, "replace", refuse), \
                mock.patch.object(portable.time, "sleep"):
            with self.assertRaises(SystemExit) as e:
                tracker.save(Workbook())
        self.assertEqual(str(e.exception), "Close the tracker in Excel, then try again.")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["t.xlsx"])
        self.assertEqual(xlsx.read_bytes(), before)
        self.assertIsNone(tracker._lock_fd)


class OpenTests(Case):
    def popen(self, code=0):
        proc = mock.Mock()
        proc.wait.return_value = code
        return mock.patch.object(portable.subprocess, "Popen", return_value=proc)

    def test_mac_uses_open_and_linux_xdg_open_with_no_shell(self):
        for mac, word in ((True, "open"), (False, "xdg-open")):
            with self.subTest(word=word), mock.patch.object(portable, "WINDOWS", False), \
                    mock.patch.object(portable, "MAC", mac), self.popen() as popen:
                portable.open_path(self.dir / "cv.pdf")
                self.assertEqual(popen.call_args.args[0], [word, str(self.dir / "cv.pdf")])
                self.assertNotIn("shell", popen.call_args.kwargs)

    def test_windows_uses_startfile(self):
        self.windows()
        with mock.patch.object(portable.os, "startfile", create=True) as start, \
                mock.patch.object(portable.subprocess, "Popen", side_effect=AssertionError("no open on Windows")):
            portable.open_path(self.dir / "cv.pdf")
        start.assert_called_once_with(str(self.dir / "cv.pdf"))

    def test_a_viewer_that_fails_raises(self):
        with mock.patch.object(portable, "WINDOWS", False), self.popen(code=1):
            with self.assertRaises(OSError):
                portable.open_path(self.dir / "cv.pdf")

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), mock.patch.object(portable, "ROOT", self.dir / "repo"):
            try:
                code = portable.main(list(argv))
            except SystemExit as e:
                code, msg = 1, str(e.code)
                err.write(msg + "\n")
        return code, out.getvalue(), err.getvalue()

    def test_the_command_opens_a_file_inside_the_folder_and_says_so(self):
        repo = self.dir / "repo"
        (repo / "cv").mkdir(parents=True)
        (repo / "cv" / "main_example.pdf").write_bytes(b"%PDF-1.4")
        with mock.patch.object(portable, "open_path") as opened:
            code, out, err = self.cli("open", "cv/main_example.pdf")
        self.assertEqual((code, out, err), (0, "Opened cv/main_example.pdf.\n", ""))
        opened.assert_called_once()
        self.assertTrue(portable.same_path(opened.call_args.args[0], repo / "cv" / "main_example.pdf"))

    def test_the_command_refuses_with_one_line(self):
        repo = self.dir / "repo"
        (repo / "scripts").mkdir(parents=True)
        (repo / "scripts" / "x.py").write_text("print(1)\n", encoding="utf-8")
        (self.dir / "outside.pdf").write_bytes(b"%PDF-1.4")
        cases = ["cv/missing.pdf", str(self.dir / "outside.pdf"), "../outside.pdf", "scripts/x.py", "scripts"]
        try:
            (repo / "link.pdf").symlink_to(self.dir / "outside.pdf")
            cases.append("link.pdf")
        except (OSError, NotImplementedError):
            pass
        for arg in cases:
            with self.subTest(arg=arg), mock.patch.object(portable, "open_path") as opened:
                code, out, err = self.cli("open", arg)
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(len(err.strip().splitlines()), 1, err)
                self.assertTrue(err.startswith("Not opened: "), err)
                opened.assert_not_called()

    def test_the_command_line_form_the_kit_uses(self):
        r = subprocess.run([sys.executable, "scripts/portable.py", "open", "cv/no_such_file.pdf"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertEqual(r.stderr.strip(), "Not opened: cv/no_such_file.pdf is not a file inside this folder.")
        r = subprocess.run([sys.executable, "scripts/portable.py"], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn("python3 scripts/portable.py open <path>", r.stderr)


class NoFcntlAtImportTests(unittest.TestCase):
    def test_every_script_imports_with_no_fcntl(self):
        names = [p.stem for p in scripts()]
        code = (
            "import sys, types\n"
            "sys.modules['fcntl'] = None\n"
            "import subprocess  # it reads msvcrt at import to tell Windows apart, so it comes before the stub\n"
            "sys.modules['msvcrt'] = types.ModuleType('msvcrt')\n"
            f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
            "import importlib\n"
            "bad = []\n"
            f"for name in {names!r}:\n"
            "    try:\n"
            "        importlib.import_module(name)\n"
            "    except BaseException as e:\n"
            "        bad.append(f'{name}: {type(e).__name__}: {e}')\n"
            "print('\\n'.join(bad))\n"
            "sys.exit(1 if bad else 0)\n"
        )
        env = {k: v for k, v in os.environ.items() if k not in ("JOB_TIMED",)}
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("portable", names)


def _calls(tree):
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call)]


def _kw(call, name):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _name(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _is_true(node):
    return isinstance(node, ast.Constant) and node.value is True


class StaticTests(unittest.TestCase):
    """What breaks on Windows, read from the source of every script."""

    def found(self, check):
        hits = []
        for p in scripts():
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
            hits += [f"{p.name}:{line}" for line in check(p, tree)]
        return hits

    def test_only_portable_imports_fcntl(self):
        def check(p, tree):
            for n in ast.walk(tree):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) else []
                if "fcntl" in mods and p.name != "portable.py":
                    yield n.lineno
        self.assertEqual(self.found(check), [])

    def test_no_date_format_asks_for_no_padding(self):
        def check(p, tree):
            for c in _calls(tree):
                if _name(c) == "strftime" and any(isinstance(a, ast.Constant) and "%-" in str(a.value) for a in c.args):
                    yield c.lineno
            for n in ast.walk(tree):
                if isinstance(n, ast.FormattedValue) and n.format_spec is not None and "%-" in ast.unparse(n.format_spec):
                    yield n.lineno
        self.assertEqual(self.found(check), [])

    def test_every_read_text_and_write_text_names_its_encoding(self):
        def check(p, tree):
            for c in _calls(tree):
                if _name(c) in ("read_text", "write_text") and isinstance(c.func, ast.Attribute) and _kw(c, "encoding") is None:
                    yield c.lineno
        self.assertEqual(self.found(check), [])

    def test_every_text_open_names_its_encoding(self):
        def check(p, tree):
            for c in _calls(tree):
                f = c.func
                builtin = isinstance(f, ast.Name) and f.id == "open"
                fdopen = isinstance(f, ast.Attribute) and f.attr == "fdopen"
                if not (builtin or fdopen):
                    continue
                mode = c.args[1] if len(c.args) > 1 else _kw(c, "mode")
                if isinstance(mode, ast.Constant) and "b" in str(mode.value):
                    continue
                if _kw(c, "encoding") is None:
                    yield c.lineno
        self.assertEqual(self.found(check), [])

    def test_every_text_subprocess_names_its_encoding(self):
        def check(p, tree):
            for c in _calls(tree):
                if _name(c) in ("run", "Popen", "check_output", "check_call", "call") and \
                        (_is_true(_kw(c, "text")) or _is_true(_kw(c, "universal_newlines"))) and _kw(c, "encoding") is None:
                    yield c.lineno
        self.assertEqual(self.found(check), [])

    def test_no_shell_and_no_posix_only_calls(self):
        posix_only = {"killpg", "getuid", "geteuid", "uname", "fork", "getpgid", "setsid"}

        def check(p, tree):
            if p.name == "portable.py":
                return
            for c in _calls(tree):
                if _is_true(_kw(c, "shell")) or (isinstance(c.func, ast.Attribute) and c.func.attr in posix_only):
                    yield c.lineno
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute) and n.attr in ("SIGKILL", "SIGALRM") or \
                        isinstance(n, (ast.Import, ast.ImportFrom)) and any(
                            m in ("pwd", "grp", "resource", "termios", "signal")
                            for m in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module])):
                    yield n.lineno
        self.assertEqual(self.found(check), [])


if __name__ == "__main__":
    unittest.main()
