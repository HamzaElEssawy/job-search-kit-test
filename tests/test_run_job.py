"""Tests for scripts/run_job.py.

Every test points JOB_CONTROLS at a controls file in a temp folder and LOGS at a temp
folder. The real sweep test runs on a copy of the tracker through TRACKER_XLSX, so the
real workbook is never written. No Desktop task is made.
"""

import datetime as dt
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import portable  # noqa: E402
import run_job  # noqa: E402

ON = """\
[schedule]
# x. Read by: scripts/run_job.py
enabled = {master}
# x. Read by: scripts/run_job.py
note = "test"

[schedule.{job}]
# x. Read by: scripts/run_job.py
enabled = {job_on}

[replies]
# x. Read by: scripts/tracker.py
follow_up_days = 7
# x. Read by: scripts/tracker.py
no_response_days = 30
"""


class RunJobCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.logs = self.dir / "logs"
        for p in (mock.patch.object(run_job, "LOGS", self.logs),
                  mock.patch.object(run_job, "SESSIONS", self.dir / "no_sessions"),
                  mock.patch.object(run_job, "main_folder", return_value=(True, ""))):
            p.start()
            self.addCleanup(p.stop)
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def controls(self, master="true", job="echo", job_on="true"):
        self.n += 1
        p = self.dir / f"controls_{self.n}.toml"
        p.write_text(ON.format(master=master, job=job, job_on=job_on), encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"JOB_CONTROLS": str(p)})
        patch.start()
        self.addCleanup(patch.stop)

    def jobs(self, **steps):
        jobs = {name: {"what": name, "steps": s, "writes_tracker": True, "timeout": 30,
                       "task": f"job-search-{name}", "when": "daily at 08:30"} for name, s in steps.items()}
        patch = mock.patch.dict(run_job.JOBS, jobs, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = run_job.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def log(self, job="echo"):
        return (self.logs / job / f"{dt.date.today().isoformat()}.log").read_text(encoding="utf-8")


class SwitchTests(RunJobCase):
    def test_runs_when_both_switches_are_on(self):
        self.controls()
        self.jobs(echo=[[run_job.PY, "-c", "print('hello from the job')"]])
        code, out, _ = self.main("echo")
        self.assertEqual(code, 0)
        self.assertIn("done", out)
        log = self.log()
        self.assertIn("hello from the job", log)
        self.assertIn("exit 0", log)
        self.assertIn("echo done", log)

    def test_master_off_runs_nothing(self):
        self.controls(master="false")
        marker = self.dir / "ran"
        self.jobs(echo=[[run_job.PY, "-c", f"open({str(marker)!r}, 'w')"]])
        code, out, _ = self.main("echo")
        self.assertEqual(code, 0)
        self.assertFalse(marker.exists())
        self.assertIn("schedule.enabled is false", self.log())

    def test_job_off_runs_nothing(self):
        self.controls(job_on="false")
        marker = self.dir / "ran"
        self.jobs(echo=[[run_job.PY, "-c", f"open({str(marker)!r}, 'w')"]])
        self.assertEqual(self.main("echo")[0], 0)
        self.assertFalse(marker.exists())
        self.assertIn("schedule.echo.enabled is false", self.log())

    def test_job_without_its_own_table_is_off(self):
        self.controls(job="other")
        self.jobs(echo=[[run_job.PY, "-c", "print(1)"]])
        self.assertEqual(self.main("echo")[0], 0)
        self.assertIn("[schedule.echo] has no enabled switch", self.log())

    def test_a_broken_controls_file_is_logged_and_refused(self):
        p = self.dir / "broken.toml"
        p.write_text("[schedule\n", encoding="utf-8")
        self.jobs(echo=[[run_job.PY, "-c", "print(1)"]])
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(p)}):
            code, _, err = self.main("echo")
        self.assertEqual(code, 1)
        self.assertIn("does not parse", self.log())


class SafetyTests(RunJobCase):
    def test_refuses_outside_the_main_folder(self):
        self.controls()
        marker = self.dir / "ran"
        self.jobs(echo=[[run_job.PY, "-c", f"open({str(marker)!r}, 'w')"]])
        with mock.patch.object(run_job, "main_folder", return_value=(False, "x is a worktree")):
            code, _, err = self.main("echo")
        self.assertEqual(code, 1)
        self.assertFalse(marker.exists())
        self.assertIn("refused: x is a worktree", self.log())

    def test_a_second_run_skips_while_the_first_holds_the_lock(self):
        self.controls()
        marker = self.dir / "ran"
        self.jobs(echo=[[run_job.PY, "-c", f"open({str(marker)!r}, 'w')"]])
        held = run_job.take_lock("echo")
        try:
            code, out, _ = self.main("echo")
        finally:
            portable.unlock(held)
            held.close()
        self.assertEqual(code, 0)
        self.assertFalse(marker.exists())
        self.assertIn("another run of this job holds its lock", self.log())
        self.assertEqual(self.main("echo")[0], 0)
        self.assertTrue(marker.exists())

    def test_the_lock_is_released_after_a_run(self):
        self.controls()
        self.jobs(echo=[[run_job.PY, "-c", "print(1)"]])
        self.main("echo")
        with open(self.logs / "echo" / ".lock", "a", encoding="utf-8") as f:
            portable.lock(f, block=False)  # raises if still held
            portable.unlock(f)

    def test_a_failed_step_stops_the_job(self):
        self.controls()
        marker = self.dir / "ran"
        self.jobs(echo=[[run_job.PY, "-c", "import sys; print('boom'); sys.exit(3)"],
                        [run_job.PY, "-c", f"open({str(marker)!r}, 'w')"]])
        code, _, _ = self.main("echo")
        self.assertEqual(code, 3)
        self.assertFalse(marker.exists())
        log = self.log()
        self.assertIn("boom", log)
        self.assertIn("exit 3", log)
        self.assertIn("echo failed", log)

    def test_a_step_past_its_time_limit_stops(self):
        self.controls()
        self.jobs(echo=[[run_job.PY, "-c", "import time; time.sleep(5)"]])
        with mock.patch.dict(run_job.JOBS["echo"], {"timeout": 0.5}):
            code, _, _ = self.main("echo")
        self.assertEqual(code, 1)
        self.assertIn("timed out", self.log())

    def test_steps_run_from_the_repo_folder(self):
        self.controls()
        self.jobs(echo=[[run_job.PY, "-c", "import os; print('cwd', os.getcwd())"]])
        self.main("echo")
        self.assertIn(f"cwd {run_job.ROOT}", self.log())


class MainFolderTests(unittest.TestCase):
    def test_this_checkout_is_judged_by_git(self):
        ok, why = run_job.main_folder()
        git_dir = run_job.git("rev-parse", "--absolute-git-dir")
        in_worktree = "/worktrees/" in (git_dir or "")
        self.assertEqual(ok, not in_worktree and run_job.git("branch", "--show-current") == "main", why)
        if in_worktree:
            self.assertIn("worktree", why)

    def test_a_folder_outside_git_is_refused(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run_job, "ROOT", Path(d)):
            ok, why = run_job.main_folder()
        self.assertFalse(ok)
        self.assertIn("not a git folder", why)


class TaskTests(RunJobCase):
    def test_task_sentence_makes_a_local_task_in_this_folder(self):
        self.controls(job="sweep")
        code, out, _ = self.main("task", "sweep")
        self.assertEqual(code, 0)
        for part in ("named job-search-sweep", "only on this computer", "daily at 08:30",
                     f"in the folder {run_job.ROOT},", "not in a worktree",
                     "`python3 scripts/run_job.py sweep`", "Run no other command"):
            self.assertIn(part, out)

    def test_task_refuses_outside_the_main_folder(self):
        self.controls(job="sweep")
        with mock.patch.object(run_job, "main_folder", return_value=(False, "a worktree")):
            code, _, err = self.main("task", "sweep")
        self.assertEqual(code, 1)
        self.assertIn("main folder", err)

    def test_every_job_names_its_desktop_task(self):
        for job, spec in run_job.JOBS.items():
            with self.subTest(job=job):
                self.assertTrue(spec["task"].startswith("job-search-"))
                self.assertTrue(spec["when"])
                self.assertTrue(spec["runs_now"])

    def test_list_shows_switches_timer_and_last_run(self):
        self.controls(job="sweep", master="false")
        with mock.patch.dict(run_job.JOBS["sweep"], {"made": "2026-10-29"}), mock.patch.dict(run_job.JOBS["apply"]):
            run_job.JOBS["apply"].pop("made", None)  # a starter kit ships no made day, so the test holds there too
            code, out, _ = self.main("list")
        self.assertEqual(code, 0)
        self.assertIn("schedule.enabled = false", out)
        self.assertIn("runs: no, schedule.enabled is false", out)
        self.assertIn("timer: Desktop scheduled task job-search-sweep, daily at 08:30", out)
        self.assertIn(f"timer: {run_job.NO_TIMER}", out)
        self.assertIn("last: never ran", out)

    def test_bad_arguments_exit_2(self):
        self.controls()
        for args in ([], ["nope"], ["task"], ["task", "nope"], ["sweep", "extra"], ["plist", "sweep"]):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args)[0], 2)


class ApplyJobTests(RunJobCase):
    """The apply job: its session follows the Apply steps of scripts/control_page.py. It starts on his yes."""

    def test_off_by_default(self):
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(ROOT / "config" / "controls.toml")}):
            code, out, _ = self.main("apply")
        self.assertEqual((code, out), (0, "apply: off (schedule.apply.enabled is false), nothing ran\n"))
        self.assertIn("off: schedule.apply.enabled is false", self.log("apply"))

    def test_on_it_says_which_steps_to_follow_and_runs_nothing(self):
        self.controls(job="apply")
        with mock.patch.object(run_job.subprocess, "run") as sub:
            code, out, _ = self.main("apply")
        sub.assert_not_called()
        self.assertEqual((code, out), (0, "apply: on. Follow the steps in scripts/control_page.py, section Apply.\n"))
        self.assertIn("apply on, its session follows scripts/control_page.py, section Apply", self.log("apply"))
        self.assertNotIn(" done", self.log("apply"))  # the session does the work, so the run is not counted as a job run

    def test_it_runs_from_the_main_folder_only_and_one_at_a_time(self):
        self.controls(job="apply")
        with mock.patch.object(run_job, "main_folder", return_value=(False, "x is a worktree")):
            code, out, err = self.main("apply")
        self.assertEqual(code, 1)
        self.assertNotIn("Follow the steps", out)
        self.assertIn("refused: x is a worktree", self.log("apply"))
        held = run_job.take_lock("apply")
        try:
            code, out, _ = self.main("apply")
        finally:
            portable.unlock(held)
            held.close()
        self.assertEqual((code, out), (0, "apply: another run is still going, skipped\n"))
        with mock.patch.object(run_job, "main_folder", return_value=(False, "a worktree")):
            self.assertEqual(self.main("task", "apply")[0], 1)

    def test_a_live_lease_skips_the_run_and_a_spent_one_does_not(self):
        """The Apply steps hold the lease from marks to done, after this script has let its lock go."""
        self.controls(job="apply")
        self.assertEqual(run_job.take_lease("apply", "/tmp/F1"), (True, ""))
        self.assertEqual(run_job.take_lease("apply", "/tmp/F1"), (True, ""))  # the same run takes it again
        ok, why = run_job.take_lease("apply", "/tmp/F2")
        self.assertFalse(ok)
        self.assertIn("another apply run holds its lease since", why)
        self.assertIn("/tmp/F1", why)
        code, out, _ = self.main("apply")
        self.assertEqual((code, out), (0, "apply: another run is still going, skipped\n"))
        self.assertIn("skipped: another apply run holds its lease", self.log("apply"))
        self.assertFalse(run_job.give_lease("apply", "/tmp/F2"))  # only its holder gives it back
        self.assertTrue(run_job.give_lease("apply", "/tmp/F1"))
        self.assertTrue(self.main("apply")[1].startswith("apply: on."))
        run_job.take_lease("apply", "/tmp/F3")
        with mock.patch.object(run_job.time, "time", return_value=run_job.time.time() + run_job.LEASE_S + 1):
            self.assertTrue(self.main("apply")[1].startswith("apply: on."))  # a run that died never blocks the next
            self.assertEqual(run_job.take_lease("apply", "/tmp/F4"), (True, ""))

    def test_only_the_on_line_lets_the_session_go_on(self):
        """The task sentence goes on only on a line that starts with "apply: on.". Every other result stops it."""
        sentence = run_job.task("apply")
        self.assertIn("If the line it prints does not start with `apply: on.`, reply with that line and stop.", sentence)
        results = []
        self.controls(job="apply", job_on="false")
        results.append(self.main("apply"))
        self.controls(job="apply")
        with mock.patch.object(run_job, "main_folder", return_value=(False, "x is a worktree")):
            results.append(self.main("apply"))
        held = run_job.take_lock("apply")
        try:
            results.append(self.main("apply"))
        finally:
            portable.unlock(held)
            held.close()
        run_job.take_lease("apply", "/tmp/F1")
        results.append(self.main("apply"))
        run_job.give_lease("apply", "/tmp/F1")
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(self.dir / "missing.toml")}):
            results.append(self.main("apply"))
        for code, out, err in results:
            with self.subTest(out=out, err=err):
                self.assertTrue((out + err).strip())
                self.assertFalse((out + err).startswith("apply: on."))
        self.assertTrue(self.main("apply")[1].startswith("apply: on."))

    def test_its_task_sentence_runs_sonnet_on_the_apply_steps(self):
        self.controls(job="apply")
        code, out, _ = self.main("task", "apply")
        self.assertEqual(code, 0)
        for part in ("named job-search-apply", "only on this computer", "hourly", f"in the folder {run_job.ROOT},",
                     "not in a worktree", "in auto mode with the Sonnet model", "`python3 scripts/run_job.py apply`",
                     "does not start with `apply: on.`, reply with that line and stop",
                     "scripts/control_page.py, section Apply", "`apply --timer`", "Commit only the files this run changed",
                     "Never push and never send anything to a company", "Reply with one line of what changed"):
            self.assertIn(part, out)
        self.assertNotIn("If it says off", out)
        self.assertNotIn("Haiku", out)
        self.assertNotIn("Run no other command", out)
        self.assertNotIn("ListAgents", out)

    def test_sweep_and_find_keep_their_sentence(self):
        for job in ("sweep", "find"):
            with self.subTest(job=job):
                text = run_job.task(job)
                self.assertIn("in auto mode with the Haiku model", text)
                self.assertIn(f"Run `python3 scripts/run_job.py {job}` from this folder and reply with the last line it prints. "
                              "Run no other command, edit no file and make no commit.", text)

class SessionGateTests(RunJobCase):
    """The apply job stands aside for a session open in the main folder, read from the app's session files."""

    def session(self, name="1", **fields):
        d = self.dir / "sessions"
        d.mkdir(exist_ok=True)
        body = {"pid": os.getpid(), "cwd": str(run_job.ROOT), "status": "busy", "updatedAt": time.time() * 1000}
        (d / f"{name}.json").write_text(json.dumps({**body, **fields}), encoding="utf-8")
        return d

    def gate(self, d, parents=()):
        with mock.patch.object(run_job, "SESSIONS", d), mock.patch.object(run_job, "_self_and_parents", return_value=set(parents)):
            return run_job.session_open()

    def test_gate_another_live_busy_session_is_open(self):
        is_open, why = self.gate(self.session())
        self.assertTrue(is_open)
        self.assertIn("is busy", why)

    def test_gate_an_idle_session_counts_only_while_it_is_fresh(self):
        self.assertTrue(self.gate(self.session(status="idle"))[0])
        old = (time.time() - run_job.SESSION_FRESH_S - 60) * 1000
        self.assertEqual(self.gate(self.session(status="idle", updatedAt=old)), (False, ""))

    def test_gate_a_dead_pid_and_another_folder_are_left_out(self):
        self.assertEqual(self.gate(self.session(pid=2 ** 22 + 12345)), (False, ""))
        self.assertEqual(self.gate(self.session(cwd="/somewhere/else")), (False, ""))

    def test_gate_this_process_and_its_parents_are_left_out(self):
        self.assertEqual(self.gate(self.session(), parents=[os.getpid()]), (False, ""))
        self.assertIn(os.getpid(), run_job._self_and_parents())
        if os.getppid() > 1:  # in a container the parent can be its first process, which the walk leaves out
            self.assertIn(os.getppid(), run_job._self_and_parents())

    def test_gate_an_unreadable_file_fails_shut_and_says_so(self):
        d = self.session()
        here = str(run_job.ROOT)
        # "short" names this test's own pid, alive on every system: Windows has no process 1 (GitHub's Windows run, 5 Nov)
        for name, text in (("bad", "not json"), ("short", json.dumps({"pid": os.getpid(), "cwd": here})), ("list", "[1]"),
                           ("typed", json.dumps({"pid": "1", "cwd": here, "status": "idle", "updatedAt": 1}))):
            with self.subTest(name=name):
                for f in d.glob("*.json"):
                    f.unlink()
                (d / f"{name}.json").write_text(text, encoding="utf-8")
                is_open, why = self.gate(d)
                self.assertTrue(is_open)
                self.assertIn(f"{name}.json could not be read", why)

    def test_gate_a_leftover_file_of_a_dead_session_or_another_folder_blocks_nothing(self):
        d = self.session()
        for f in d.glob("*.json"):
            f.unlink()
        (d / "dead.json").write_text(json.dumps({"pid": 2 ** 22 + 12345, "cwd": str(run_job.ROOT)}), encoding="utf-8")
        (d / "other.json").write_text(json.dumps({"pid": os.getpid(), "cwd": "/somewhere/else"}), encoding="utf-8")
        self.assertEqual(self.gate(d), (False, ""))

    @unittest.skipIf(portable.WINDOWS, "On Windows portable.started is None: a session file's start time has no known "
                                       "form there, so a reused pid still counts as open and a timer gives way")
    def test_gate_a_reused_pid_is_not_the_session_its_file_names(self):
        self.assertEqual(self.gate(self.session(procStart="Thu Jan  1 00:00:00 2026")), (False, ""))
        real = run_job.subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())], capture_output=True, text=True).stdout
        self.assertTrue(self.gate(self.session(procStart=real))[0])

    def test_gate_no_session_folder_is_not_open(self):
        self.assertEqual(self.gate(self.dir / "never_made"), (False, ""))

    def test_gate_the_apply_job_prints_its_line_and_stops(self):
        self.controls(job="apply")
        with mock.patch.object(run_job, "session_open", return_value=(True, "session 12 is busy")):
            code, out, _ = self.main("apply")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("apply: a session is open in the main folder, left for it"), out)
        self.assertFalse(out.startswith("apply: on."))
        self.assertIn("session 12 is busy", self.log("apply"))


class PickupAndDiagnoseTests(RunJobCase):
    """The pickup job runs his presses that need no Chrome on a timer after his yes. The diagnose job runs each Monday."""

    def test_pickup_on_follows_the_pickup_steps_and_shares_the_apply_lease(self):
        self.controls(job="pickup")
        with mock.patch.object(run_job.subprocess, "run") as sub:
            code, out, _ = self.main("pickup")
        sub.assert_not_called()
        self.assertEqual((code, out), (0, "pickup: on. Follow the steps in scripts/run_action.py, section Pickup.\n"))
        run_job.take_lease("apply", "/tmp/F1")  # run_action.py holds the apply job's lease from check to finish
        code, out, _ = self.main("pickup")
        self.assertEqual(out, "pickup: another run is still going, skipped\n")
        self.assertIn("another apply run holds its lease", self.log("pickup"))

    def test_pickup_stands_aside_for_an_open_session_and_diagnose_does_not(self):
        with mock.patch.object(run_job, "session_open", return_value=(True, "session 12 is busy")):
            self.controls(job="pickup")
            self.assertTrue(self.main("pickup")[1].startswith("pickup: a session is open in the main folder"))
            self.controls(job="diagnose")
            self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))

    def test_pickup_task_sentence_runs_the_pickup_steps_with_the_timer_flag(self):
        text = run_job.task("pickup")
        for part in ("named job-search-pickup", "every 3 hours from 08:00 to 22:00", "with the Sonnet model",
                     "does not start with `pickup: on.`, reply with that line and stop",
                     "Pickup steps of scripts/run_action.py", f"{run_job.TIMED}=1 in front of every command",
                     "`check F --timer`", "No action waits.", "stop at once", "Never open Chrome", "never push"):
            self.assertIn(part, text)
        self.assertNotIn("Do not run the Pickup steps", text)

    def test_diagnose_task_sentence(self):
        text = run_job.task("diagnose")
        for part in ("named job-search-diagnose", "weekly on Monday at 08:00", "`python3 scripts/diagnose.py facts`",
                     "`python3 scripts/diagnose.py write <file>`", "does not start with `diagnose: on.`", "make no commit"):
            self.assertIn(part, text)

    def test_neither_takes_a_press(self):
        for job in ("pickup", "diagnose"):
            self.controls(job=job)
            self.assertEqual(self.main(job, "--now")[0], 2)


class ByHandTests(RunJobCase):
    """A press on the control page runs the job with its timer switches off, and says what came of it."""

    def test_a_press_runs_though_the_timer_switches_are_off(self):
        self.controls(master="false", job="find", job_on="false")
        ran = mock.Mock(returncode=0, stdout="boards: 3 boards, 2 new\n", stderr="")
        with mock.patch.object(run_job.subprocess, "run", return_value=ran):
            code, out, _ = self.main("find", "--now")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "find: done. boards: 3 boards, 2 new")

    def test_a_timer_run_with_the_switch_off_still_runs_nothing(self):
        self.controls(master="false", job="find", job_on="false")
        with mock.patch.object(run_job.subprocess, "run") as sub:
            self.assertEqual(self.main("find")[0], 0)
        sub.assert_not_called()

    def test_a_press_that_cannot_start_fails(self):
        self.controls(job="find")
        lock = run_job.take_lock("find")
        try:
            self.assertEqual(self.main("find", "--now")[0], 1)
            self.assertEqual(self.main("find")[0], 0)
        finally:
            lock.close()

    def test_the_apply_job_takes_no_press(self):
        self.assertEqual(self.main("apply", "--now")[0], 2)

    def test_the_last_run_reads_plainly(self):
        d = run_job.LOGS / "find"
        d.mkdir(parents=True, exist_ok=True)
        (d / "2026-10-30.log").write_text("== 2026-10-30 08:54:10 find start, pid 1\n$ x\nboards: 3\nexit 0 after 1.0 s\n== 2026-10-30 08:54:19 find done\n", encoding="utf-8")
        self.assertEqual(run_job.last_run("find"), "30 Oct 08:54, done")
        (d / "2026-10-31.log").write_text("== 2026-10-31 08:54:10 find start, pid 1\noff: schedule.enabled is false. Nothing ran.\n", encoding="utf-8")
        self.assertEqual(run_job.last_run("find"), "31 Oct, off, nothing ran")
        self.assertEqual(run_job.last_run("sweep"), "Never ran")


class RealSweepTests(RunJobCase):
    """The sweep job end to end, on a copy of the tracker."""

    def test_sweep_job_closes_stale_rows_in_the_copy(self):
        xlsx = self.dir / "tracker.xlsx"
        shutil.copyfile(ROOT / "job_search_tracker.xlsx", xlsx)
        wb = load_workbook(xlsx)
        ws = wb["Pipeline"]
        cols = [c.value for c in ws[1]]
        row = ws.max_row + 1
        old = (dt.date.today() - dt.timedelta(days=45)).isoformat()
        for name, value in (("id", 99999), ("company", "Run Job Test Co"), ("role", "Test Role"),
                            ("status", "SENT"), ("sent_date", old)):
            ws.cell(row=row, column=cols.index(name) + 1, value=value)
        wb.save(xlsx)
        self.controls(job="sweep")
        with mock.patch.dict(os.environ, {"TRACKER_XLSX": str(xlsx)}):
            code, out, err = self.main("sweep")
        self.assertEqual(code, 0, self.log("sweep"))
        self.assertIn("Run Job Test Co", self.log("sweep"))
        self.assertNotIn("log in", out)  # his line says what came of it, and he cannot open a log from the page
        self.assertRegex(out.strip(), r"^sweep: done\. \d+ row")
        wb = load_workbook(xlsx)
        arch = wb["Archive"]
        acols = [c.value for c in arch[1]]
        found = [r for r in arch.iter_rows(min_row=2, values_only=True)
                 if r[acols.index("company")] == "Run Job Test Co"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][acols.index("status")], "NO RESPONSE")


if __name__ == "__main__":
    unittest.main()
