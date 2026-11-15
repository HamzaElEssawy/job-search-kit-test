#!/usr/bin/env python3
"""What differs between macOS, Linux and Windows, in one place. The other scripts call these and never
look at the OS themselves. Standard library only, and nothing runs at import.

  lock(f, exclusive=True, block=True)  lock f, an open file or a file descriptor. fcntl.flock on macOS and
                                       Linux. On Windows msvcrt.locking of the file's first byte, and there
                                       a shared lock is an exclusive one, since Windows has none. A taken lock
                                       with block=False raises BlockingIOError on every OS
  unlock(f)                            give the lock back
  day(d)                               "5 Nov", with no 0 before the day on any OS
  pid_alive(pid)                       whether a process with this pid runs
  parent_pid(pid)                      the pid of its parent, or None when it does not read
  started(pid)                         when it started, as ps -o lstart prints it, or None
  same_path(a, b)                      whether two paths name the same place, after links and letter case
  replace(src, dst)                    os.replace. On Windows it tries again for about two seconds while
                                       another program, such as Excel, holds dst open, then raises Busy
  kill_tree(p)                         stop a Popen and the processes it started
  run_limited(argv, timeout, cwd)      run a command with a time limit. At the limit it ends the command and
                                       every process the command started, then raises TimeoutExpired
  open_path(p)                         open a file in the program the OS picks for it

Usage
  python3 scripts/portable.py open <path>   open a file inside this folder, such as a built CV PDF.
                                            A relative path is read from this folder. It refuses a path
                                            outside it, a file that is not there and a file the OS would
                                            run rather than show
"""
import errno
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
TAKEN = (errno.EACCES, getattr(errno, "EDEADLOCK", errno.EDEADLK))  # what msvcrt.locking raises on a held byte
WAIT_S = 0.05  # how often a blocking lock on Windows tries again
REPLACE_TRIES, REPLACE_STEP_S = 8, 0.25  # about two seconds for a file Excel holds open
STILL_ACTIVE = 259  # GetExitCodeProcess of a process that runs
ACCESS_DENIED = 5  # OpenProcess of a process another user runs
QUERY_LIMITED = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
SNAP_PROCESSES = 0x2  # TH32CS_SNAPPROCESS
NEW_GROUP = 0x200  # CREATE_NEW_PROCESS_GROUP, so taskkill /T finds the tree
GRACE_S = 3  # how long a stopped group may take to end before it is killed
# Files the CLI opens: ones a person reads. A script or a program would run instead of showing.
SHOWN = {".pdf", ".html", ".htm", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".txt", ".md", ".tex", ".csv",
         ".json", ".toml", ".xlsx", ".docx", ".odt", ".rtf"}


class Busy(PermissionError):
    """The file stays held by another program, such as Excel on Windows."""


def _fd(f):
    return f if isinstance(f, int) else f.fileno()


def _msvcrt():
    import msvcrt
    return msvcrt


def _at_start(fd, fn):
    """Run fn with fd at its first byte, since msvcrt locks from where the file is, then put it back."""
    pos = os.lseek(fd, 0, os.SEEK_CUR)
    os.lseek(fd, 0, os.SEEK_SET)
    try:
        fn()
    finally:
        os.lseek(fd, pos, os.SEEK_SET)


def lock(f, exclusive=True, block=True):
    """Lock f until unlock(f) or until it is closed. With block it waits as long as another holds it."""
    if WINDOWS:
        m, fd = _msvcrt(), _fd(f)
        while True:
            try:
                _at_start(fd, lambda: m.locking(fd, m.LK_NBLCK, 1))
                return
            except OSError as e:
                if e.errno not in TAKEN:
                    raise
                if not block:
                    raise BlockingIOError(errno.EAGAIN, "the lock is held") from e
            time.sleep(WAIT_S)
    import fcntl
    fcntl.flock(f, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | (0 if block else fcntl.LOCK_NB))


def unlock(f):
    """Give the lock on f back. A file with no lock is left as it is, as flock does."""
    if WINDOWS:
        m, fd = _msvcrt(), _fd(f)
        try:
            _at_start(fd, lambda: m.locking(fd, m.LK_UNLCK, 1))
        except OSError as e:
            if e.errno not in TAKEN:
                raise
        return
    import fcntl
    fcntl.flock(f, fcntl.LOCK_UN)


def day(d):
    """"5 Nov". strftime("%-d") gives it on macOS and Linux only, and Windows refuses it."""
    return f"{d.day} {d:%b}"


def _kernel32():
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = ctypes.c_void_p
    k.OpenProcess.restype = h
    k.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
    k.GetExitCodeProcess.argtypes = (h, ctypes.POINTER(ctypes.c_ulong))
    k.CreateToolhelp32Snapshot.restype = h
    k.CreateToolhelp32Snapshot.argtypes = (ctypes.c_ulong, ctypes.c_ulong)
    k.Process32FirstW.argtypes = (h, ctypes.c_void_p)
    k.Process32NextW.argtypes = (h, ctypes.c_void_p)
    k.CloseHandle.argtypes = (h,)
    return k


def _last_error():
    import ctypes
    return ctypes.get_last_error()


def pid_alive(pid):
    """Whether a process with this pid runs. One this user may not reach still runs. On Windows
    os.kill(pid, 0) would send Ctrl+C, so the process is asked for its exit code instead."""
    if WINDOWS:
        import ctypes
        k = _kernel32()
        h = k.OpenProcess(QUERY_LIMITED, False, pid)
        if not h:
            return _last_error() == ACCESS_DENIED
        try:
            code = ctypes.c_ulong()
            if not k.GetExitCodeProcess(h, ctypes.byref(code)):
                return True  # it is there and its state does not read
            return code.value == STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _entry():
    import ctypes
    u = ctypes.c_ulong

    class Entry(ctypes.Structure):  # PROCESSENTRY32W
        _fields_ = [("dwSize", u), ("cntUsage", u), ("th32ProcessID", u), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", u), ("cntThreads", u), ("th32ParentProcessID", u), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", u), ("szExeFile", ctypes.c_wchar * 260)]
    e = Entry()
    e.dwSize = ctypes.sizeof(Entry)
    return e


def parent_pid(pid):
    """The pid of pid's parent, or None when it does not read."""
    if WINDOWS:
        import ctypes
        k = _kernel32()
        snap = k.CreateToolhelp32Snapshot(SNAP_PROCESSES, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            return None
        try:
            e = _entry()
            more = k.Process32FirstW(snap, ctypes.byref(e))
            while more:
                if e.th32ProcessID == pid:
                    return int(e.th32ParentProcessID)
                more = k.Process32NextW(snap, ctypes.byref(e))
            return None
        finally:
            k.CloseHandle(snap)
    r = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=10)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def started(pid):
    """When pid started, as ps -o lstart= prints it with single spaces, or None when it does not read.
    On Windows it is None: the start time a Claude session file holds there has no known form to compare with."""
    if WINDOWS:
        return None
    r = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=10)
    return " ".join(r.stdout.split()) or None


def has_git(root):
    """True when root holds a git record (.git, a folder or a worktree's file). A folder without one runs no git
    command: on a Mac without the developer tools, git itself opens their install box, and on Windows or Linux git
    may not be installed yet."""
    return (Path(root) / ".git").exists()


def same_path(a, b):
    """Whether a and b name the same place, after links. On Windows letter case and slashes do not count."""
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError, TypeError):
        return False


def _inside(p, root):
    a, b = os.path.normcase(os.path.realpath(p)), os.path.normcase(os.path.realpath(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:  # another drive on Windows
        return False


def replace(src, dst):
    """os.replace(src, dst). On Windows a file another program holds open cannot be replaced, so it tries
    again for about two seconds and then raises Busy. Elsewhere it is os.replace as it is."""
    if not WINDOWS:
        os.replace(src, dst)
        return
    for n in range(REPLACE_TRIES):
        try:
            os.replace(src, dst)
            return
        except PermissionError as e:
            if n == REPLACE_TRIES - 1:
                raise Busy(e.errno, e.strerror, e.filename) from e
        time.sleep(REPLACE_STEP_S)


def kill_tree(p):
    """Stop p, a subprocess.Popen, and the processes it started. On macOS and Linux p runs in its own
    session (start_new_session=True), so its whole group is killed. Windows has no group, so taskkill
    stops the tree."""
    if WINDOWS:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
        except (OSError, subprocess.SubprocessError):
            pass
        p.kill()
        return
    import signal
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except OSError:
        p.kill()


def end_tree(p):
    """End p, a Popen started by run_limited, and every process it started. On macOS and Linux the whole group is
    asked to stop, given GRACE_S, then killed, so a grandchild that outlived its parent ends too. On Windows taskkill
    stops the tree."""
    if WINDOWS:
        kill_tree(p)
        return
    import signal
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except OSError:  # the group is gone already
            return
        if sig == signal.SIGTERM:
            try:
                p.wait(timeout=GRACE_S)
            except subprocess.TimeoutExpired:
                pass


def run_limited(argv, timeout, cwd=None):
    """subprocess.run(argv) with its output caught as text, in a process group of its own and with no shell. At
    timeout seconds the whole group ends, the command and every process it started, then TimeoutExpired is
    raised. subprocess.run with a timeout ends only the command, so a child such as the unittest run of
    control_page.py checks went on with no lease (found 12 Nov, fixed 13 Nov)."""
    group = {"creationflags": NEW_GROUP} if WINDOWS else {"start_new_session": True}
    p = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", **group)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        end_tree(p)
        try:
            out, err = p.communicate(timeout=GRACE_S)
        except subprocess.TimeoutExpired:  # a process outside the group still holds the output open
            p.kill()
            out, err = "", ""
        raise subprocess.TimeoutExpired(argv, timeout, output=out, stderr=err) from None
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


def open_path(p):
    """Open the file p in the program the OS picks for it. Raises OSError when that does not start."""
    p = str(p)
    if WINDOWS:
        os.startfile(p)
        return
    argv = ["open", p] if MAC else ["xdg-open", p]
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        code = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        return  # the viewer it started is still opening the file
    if code:
        raise OSError(f"{argv[0]} ended with exit {code}")


def open_cli(arg):
    """The open command: one line when it opens, one plain line when it refuses."""
    p = Path(arg).expanduser()
    p = p if p.is_absolute() else ROOT / p
    if not p.is_file() or not _inside(p, ROOT):
        sys.exit(f"Not opened: {arg} is not a file inside this folder.")
    if p.suffix.lower() not in SHOWN:
        sys.exit(f"Not opened: {arg} is a {p.suffix or 'file with no type'} file, which would run rather than show.")
    try:
        open_path(p)
    except OSError as e:
        sys.exit(f"Not opened: {arg} did not open ({e}).")
    print(f"Opened {Path(os.path.realpath(p)).relative_to(os.path.realpath(ROOT)).as_posix()}.")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    if len(argv) != 2 or argv[0] != "open":
        print("Usage: python3 scripts/portable.py open <path>", file=sys.stderr)
        return 2
    return open_cli(argv[1])


if __name__ == "__main__":
    sys.exit(main())
