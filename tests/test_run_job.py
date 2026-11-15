"""Tests for scripts/run_job.py.

Every test points JOB_CONTROLS at a controls file in a temp folder and LOGS at a temp
folder. The real sweep test runs on a copy of the tracker through TRACKER_XLSX, so the
real workbook is never written. No Desktop task is made.

No test reads the owner's switches or timers. A test that needs the whole controls file copies it
through tests/rows.py, the live one or the one TEST_CONTROLS_FROM names, and writes the switches it
needs on its copy. A timer's made day is the owner's record in config/timers.toml, which a kit
ships empty, so a test that reads one sets it. So a flip on the Settings tab and a kit's blank
switches both leave these tests green, and the kit ships every one of them.
"""

import datetime as dt
import io
import json
import os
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
from tests import rows as test_rows  # noqa: E402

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
        # No test starts a real daily run or commits in this checkout: the spawn is a stand-in, and the tracker's git
        # state reads as no record, so a run commits nothing. The tests of each hold their own temp folder or repo.
        self.spawn = mock.Mock(return_value=mock.Mock(pid=4242))
        for p in (mock.patch.object(run_job, "LOGS", self.logs),
                  mock.patch.object(run_job, "SESSIONS", self.dir / "no_sessions"),
                  mock.patch.object(run_job, "main_folder", return_value=(True, "")),
                  mock.patch.object(run_job, "_spawn", self.spawn),
                  mock.patch.object(run_job, "_tracker_state", return_value=None)):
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

    def copied(self, values, hand=None):
        """A copy of the whole controls file through tests/rows.py, with values ({dotted key: value}) written on it and
        hand written as a hand edit leaves it (rows.by_hand), for a value set refuses, read through JOB_CONTROLS from
        here on."""
        self.n += 1
        p = test_rows.by_hand(test_rows.controls_to(self.dir / f"controls_{self.n}.toml", values), hand or {})
        patch = mock.patch.dict(os.environ, {"JOB_CONTROLS": str(p)})
        patch.start()
        self.addCleanup(patch.stop)
        return p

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
        """The sentence his live sweep task was made from on 29 Oct. It stays as the record of that task, at its own time,
        while the sweep rides on the press timer."""
        out = run_job.task("sweep")
        for part in ("named job-search-sweep", "only on this computer", "daily at 08:30",
                     f"in the folder {run_job.ROOT},", "not in a worktree",
                     "`python3 scripts/run_job.py sweep`", "Run no other command"):
            self.assertIn(part, out)

    def test_task_refuses_outside_the_main_folder(self):
        self.controls(job="pickup")
        with mock.patch.object(run_job, "main_folder", return_value=(False, "a worktree")):
            code, _, err = self.main("task", "pickup")
        self.assertEqual(code, 1)
        self.assertIn("main folder", err)

    def test_every_job_names_its_desktop_task(self):
        for job, spec in run_job.JOBS.items():
            with self.subTest(job=job):
                self.assertTrue(spec["task"].startswith("job-search-"))
                self.assertTrue(spec["when"])
                self.assertTrue(spec["runs_now"])
                # what it runs on, in plain words: F5 of the check before the merge of T27 session 5 found plain Python
                self.assertNotRegex(spec["runs_now"], r"(?i)\bpython\b|\bscripts?\b")

    def test_list_shows_switches_timer_and_last_run(self):
        self.controls(job="sweep", master="false")
        with mock.patch.dict(run_job.JOBS["pickup"], {"made": "2026-11-04"}), mock.patch.dict(run_job.JOBS["apply"]), \
                mock.patch.dict(run_job.JOBS, {"own": {"what": "own", "steps": [], "task": "job-search-own", "when": "daily at 09:00"}}):
            run_job.JOBS["apply"].pop("made", None)  # a starter kit ships no made day, so the test holds there too
            code, out, _ = self.main("list")
        self.assertEqual(code, 0)
        self.assertIn("schedule.enabled = false", out)
        self.assertIn("runs: no, schedule.enabled is false", out)
        self.assertIn("timer: Desktop scheduled task job-search-pickup, daily, with the press timer's first run", out)
        self.assertIn(f"timer: {run_job.NO_TIMER}", out)  # a job that rides on nothing and has no task made
        self.assertIn("last: never ran", out)

    def test_bad_arguments_exit_2(self):
        self.controls()
        for args in ([], ["nope"], ["task"], ["task", "nope"], ["sweep", "extra"], ["plist", "sweep"]):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args)[0], 2)


class ApplyJobTests(RunJobCase):
    """The apply job: its session follows the Apply steps of scripts/control_page.py. It starts on his yes."""

    def test_off_until_its_switch_is_on(self):
        """His yes on its card turns schedule.apply.enabled on. Until then a run says the job is off and runs nothing.
        The copy holds the whole file with the master switch on, so the line names the apply switch."""
        self.copied({"schedule.enabled": True, "schedule.apply.enabled": False})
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

    def test_a_holder_taking_its_lease_again_never_shortens_it(self):
        """Found on 14 Nov: a chat claimed presses, which holds the lease for 3 hours (map_work.CUT_S), then closed
        four of them. Each close took the lease again for 45 minutes, so the hold ended 45 minutes after the last
        close, and the 20:09 press timer run started while two claimed presses were still running in the chat. The
        same holder taking its lease again keeps the later end of the two, so a close never cuts a claim's hold."""
        import map_work
        claim = map_work.CUT_S  # the hold a claim takes, run_action.py claim
        self.assertEqual(claim, 3 * 3600)
        self.controls(job="apply")
        t0 = run_job.time.time()
        with mock.patch.object(run_job.time, "time", return_value=t0):
            self.assertEqual(run_job.take_lease("apply", "/tmp/F1", claim), (True, ""))
        with mock.patch.object(run_job.time, "time", return_value=t0 + 600):
            self.assertEqual(run_job.take_lease("apply", "/tmp/F1"), (True, ""))  # a close, ten minutes on
        with mock.patch.object(run_job.time, "time", return_value=t0 + 600 + run_job.LEASE_S + 60):
            ok, why = run_job.take_lease("apply", "/tmp/F2")  # a timer run, past the 45 minutes of the close
            self.assertFalse(ok)
            self.assertIn("/tmp/F1", why)
            self.assertIn("runs out at " + run_job.dt.datetime.fromtimestamp(t0 + claim).strftime("%H:%M"), why)
        with mock.patch.object(run_job.time, "time", return_value=t0 + claim + 1):
            self.assertEqual(run_job.take_lease("apply", "/tmp/F2"), (True, ""))  # the claim's 3 hours are over
        with mock.patch.object(run_job.time, "time", return_value=t0 + claim + 2):
            self.assertEqual(run_job.take_lease("apply", "/tmp/F2"), (True, ""))
        with mock.patch.object(run_job.time, "time", return_value=t0 + claim + 3 + run_job.LEASE_S):
            self.assertEqual(run_job.take_lease("apply", "/tmp/F3"), (True, ""))  # a short hold still ends on time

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
        """The sentence stays as the record of the hourly task card e34 weighed. The apply job rides on the press timer,
        so task apply prints that it needs no task of its own."""
        out = run_job.task("apply")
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

    def test_a_job_has_no_timer_until_its_task_is_made(self):
        """A job's made day is the day its Desktop task was made. The list names the task from then on, and says no
        timer before it. The made days here are the test's own: the owner's are a record in config/timers.toml, and a
        kit has none."""
        self.copied({"schedule.enabled": True, "schedule.sweep.enabled": True, "schedule.apply.enabled": False})
        with mock.patch.dict(run_job.JOBS["pickup"], {"when": "every 2 hours from 07:00 to 21:00"}), mock.patch.dict(run_job.JOBS["apply"]):
            run_job.JOBS["pickup"].pop("made", None)
            run_job.JOBS["apply"].pop("made", None)
            before = {j["job"]: j for j in run_job.jobs_state()}
            run_job.JOBS["pickup"]["made"] = "2026-11-04"
            jobs = {j["job"]: j for j in run_job.jobs_state()}
        # a job that rides on the press timer has a timer once the press timer's task is made, and none before
        for job in ("sweep", "find", "apply", "replies", "diagnose"):
            with self.subTest(job=job):
                self.assertEqual(before[job]["timer"], "No timer yet. It is made from its Setup card after your yes.")
                self.assertEqual(jobs[job]["timer"], f"Desktop scheduled task job-search-pickup, {run_job.JOBS[job]['when']}")
                self.assertEqual(jobs[job]["ride"], "pickup")
        self.assertEqual(jobs["pickup"]["timer"], "Desktop scheduled task job-search-pickup, every 2 hours from 07:00 to 21:00")
        self.assertEqual(jobs["pickup"]["ride"], "")
        self.assertEqual(jobs["apply"]["runs"], "no, schedule.apply.enabled is false")
        self.assertEqual(jobs["sweep"]["runs"], "yes")
        self.assertEqual(jobs["sweep"]["runs_now"], "No model of its own: it runs on your computer when the press timer starts it")
        self.assertEqual(run_job.JOBS["apply"]["steps"], [])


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

    @unittest.skipIf(portable.WINDOWS, "On Windows portable.started is None, so the pid alone counts")
    def test_gate_reads_a_utc_file_start_against_a_local_ps_start(self):
        """The app writes procStart in UTC and ps prints local time (13 Nov, Belgium: 07:20:52 in the file,
        08:20:52 from ps for the same process). Before this, every live session read as another process."""
        utc = dt.datetime(2026, 11, 13, 7, 20, 52)
        file_text = utc.strftime("%a %b %d %H:%M:%S %Y")
        old = os.environ.get("TZ")
        try:
            os.environ["TZ"] = "Europe/Brussels"
            time.tzset()
            local = dt.datetime.fromtimestamp(utc.replace(tzinfo=dt.timezone.utc).timestamp())
            ps_text = local.strftime("%a %b %e %H:%M:%S %Y")
            self.assertEqual(ps_text, "Fri Nov 13 08:20:52 2026")
            with mock.patch.object(portable, "pid_alive", return_value=True), \
                    mock.patch.object(portable, "started", return_value=ps_text):
                self.assertTrue(run_job._same_process(4242, file_text))
                self.assertTrue(run_job._same_process(4242, ps_text))  # a file in local time, as old fixtures hold
                self.assertTrue(run_job._same_process(4242, "Fri Nov 13 07:20:53 2026"))  # within one second
                later = (utc + dt.timedelta(minutes=7)).strftime("%a %b %d %H:%M:%S %Y")
                self.assertFalse(run_job._same_process(4242, later))  # a reused pid started minutes apart
                self.assertFalse(run_job._same_process(4242, "Fri Nov 13 07:20:55 2026"))
                self.assertTrue(run_job._same_process(4242, ""))  # no procStart keeps the pid
            with mock.patch.object(portable, "pid_alive", return_value=True), \
                    mock.patch.object(portable, "started", return_value=None):
                self.assertTrue(run_job._same_process(4242, file_text))  # no ps value, as on Windows, keeps the pid
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old
            time.tzset()

    @unittest.skipIf(portable.WINDOWS, "On Windows portable.started is None, so the pid alone counts")
    def test_gate_sees_this_live_process_from_a_utc_file_start(self):
        real = portable.started(os.getpid())
        when = dt.datetime.strptime(real, "%a %b %d %H:%M:%S %Y")
        utc = dt.datetime.fromtimestamp(when.timestamp(), dt.timezone.utc).strftime("%a %b %d %H:%M:%S %Y")
        self.assertTrue(self.gate(self.session(procStart=utc))[0])

    @unittest.skipIf(portable.WINDOWS, "No ps on Windows")
    def test_gate_equal_strings_still_match_and_unread_forms_fall_back_to_the_words(self):
        with mock.patch.object(portable, "pid_alive", return_value=True), \
                mock.patch.object(portable, "started", return_value="not a date"):
            self.assertTrue(run_job._same_process(4242, "not  a date"))
            self.assertFalse(run_job._same_process(4242, "another"))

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

    def test_pickup_and_diagnose_run_only_while_their_switches_are_on(self):
        """Each has its own switch in [schedule] of the whole file, under the master switch, and nothing else turns
        it on or off. His flips on the Settings tab move these switches, so the copy holds what each case needs."""
        self.copied({"schedule.enabled": True, "schedule.pickup.enabled": True, "schedule.diagnose.enabled": True})
        self.assertEqual(run_job.switched_on("pickup"), (True, ""))
        self.assertEqual(run_job.switched_on("diagnose"), (True, ""))
        self.copied({"schedule.enabled": True, "schedule.pickup.enabled": False, "schedule.diagnose.enabled": False})
        self.assertEqual(run_job.switched_on("pickup"), (False, "schedule.pickup.enabled is false"))
        self.assertEqual(run_job.switched_on("diagnose"), (False, "schedule.diagnose.enabled is false"))
        self.copied({"schedule.enabled": False, "schedule.pickup.enabled": True, "schedule.diagnose.enabled": True})
        self.assertEqual(run_job.switched_on("pickup"), (False, "schedule.enabled is false"))
        self.assertEqual(run_job.switched_on("diagnose"), (False, "schedule.enabled is false"))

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

    def test_pickup_and_diagnose_never_stand_aside_for_an_open_chat(self):
        """A chat runs his presses only at its first message, so a long chat open in the folder would hold them for
        hours. The lease and the ledger keep a chat and a timer run apart, so the press timer goes on (13 Nov)."""
        with mock.patch.object(run_job, "session_open", return_value=(True, "session 12 is busy")) as seen:
            self.controls(job="pickup")
            self.assertEqual(self.main("pickup")[1],
                             "pickup: on. Follow the steps in scripts/run_action.py, section Pickup.\n")
            self.controls(job="diagnose")
            self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))
        seen.assert_not_called()
        self.assertTrue(run_job.JOBS["pickup"].get("alone"))

    def test_pickup_task_sentence_runs_the_pickup_steps_with_the_timer_flag(self):
        with mock.patch.dict(run_job.JOBS["pickup"], {"every": "every 2 hours from 07:00 to 21:00"}):  # the test's own time
            text = run_job.task("pickup")
        for part in ("named job-search-pickup", "every 2 hours from 07:00 to 21:00", "with the Sonnet model",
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

    def test_a_run_that_handed_off_to_its_session_reads_done_from_its_record_or_started_and_never_on(self):
        """Finding day-3 of the check of T27 session 4: Settings, Agents read the weekly read as Last: 10 Nov 09:57, on.
        Its log ends on its on line, since the run handed off to its Claude session, which writes no end in the log. It
        reads done once that session left its record of the day, at the record's time, else started, with no end on
        record. A record of an earlier run that day is no end of this one. Every job whose session follows steps can end
        its log that way, and none reads the bare word on."""
        def handed(job, day="2026-11-10", at="09:57"):
            d = run_job.LOGS / job
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{day}.log").write_text(f"\n== {day} {at}:00 {job} start, pid 1\n== {day} {at}:01 {job} on, its session follows x\n"
                                          f"model: Sonnet, at {day} {at}:20\n", encoding="utf-8")
            return d
        logs = handed("diagnose")
        self.assertEqual(run_job.last_run("diagnose"), "10 Nov 09:57, started, with no end on record")
        (logs / "2026-11-10.json").write_text(json.dumps({"week": "2026-W46", "made": "2026-11-10 08:30", "findings": []}), encoding="utf-8")
        self.assertEqual(run_job.last_run("diagnose"), "10 Nov 09:57, started, with no end on record")  # a read before this run
        (logs / "2026-11-10.json").write_text(json.dumps({"week": "2026-W46", "made": "2026-11-10 10:03", "findings": []}), encoding="utf-8")
        self.assertEqual(run_job.last_run("diagnose"), "10 Nov 10:03, done")
        mail = handed("replies", "2026-11-14", "14:09")
        (mail / "last.json").write_text(json.dumps({"day": "2026-11-13", "at": "2026-11-13 17:25:00", "mails": 3, "rows": 0}), encoding="utf-8")
        self.assertEqual(run_job.last_run("replies"), "14 Nov 14:09, started, with no end on record")
        (mail / "last.json").write_text(json.dumps({"day": "2026-11-14", "at": "2026-11-14 14:11:46", "mails": 9, "rows": 1}), encoding="utf-8")
        self.assertEqual(run_job.last_run("replies"), "14 Nov 14:11, done")
        follow = [j for j, spec in run_job.JOBS.items() if spec.get("follow")]
        self.assertEqual(sorted(follow), ["apply", "diagnose", "pickup", "replies"])
        for job in follow:
            with self.subTest(job=job):
                handed(job, "2026-11-16", "08:09")  # a day after every record above
                said = run_job.last_run(job)
                self.assertFalse(said.endswith(", on"), said)
                self.assertEqual(said, "16 Nov 08:09, started, with no end on record")

    def test_the_press_timer_reads_done_once_its_timed_session_ended_its_steps(self):
        """After the fix of day-3, The press timer read every run as started, with no end on record, since its session
        wrote no end. Its timed session now leaves one as its steps end (mark_end, called by scripts/run_action.py), and
        the run reads done at that time. An end of an earlier run that day is no end of this one."""
        d = run_job.LOGS / "pickup"
        d.mkdir(parents=True, exist_ok=True)
        (d / "2026-11-16.log").write_text("\n== 2026-11-16 14:09:31 pickup start, pid 1\n"
                                          "== 2026-11-16 14:09:32 pickup on, its session follows x\n"
                                          "model: Opus 5.5, at 2026-11-16 14:09:46\n", encoding="utf-8")
        end = d / "end.json"
        end.write_text(json.dumps({"at": "2026-11-16 11:31:02"}), encoding="utf-8")  # the run of 11:09 ended
        self.assertEqual(run_job.last_run("pickup"), "16 Nov 14:09, started, with no end on record")
        end.write_text(json.dumps({"at": "2026-11-16 14:31:02"}), encoding="utf-8")
        self.assertEqual(run_job.last_run("pickup"), "16 Nov 14:31, done")
        end.unlink()
        run_job.mark_end("pickup")
        self.assertRegex(json.loads(end.read_text(encoding="utf-8"))["at"], rf"^{dt.date.today().isoformat()} \d\d:\d\d:\d\d$")


class RealSweepTests(RunJobCase):
    """The sweep job end to end, on a copy of the tracker."""

    def test_sweep_job_closes_stale_rows_in_the_copy(self):
        xlsx = test_rows.copy_to(self.dir / "tracker.xlsx")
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


MANY = """\
[schedule]
# x. Read by: scripts/run_job.py
enabled = {master}
# x. Read by: scripts/run_job.py
note = "test"
{tables}
"""

TABLE = """
[schedule.{job}]
# x. Read by: scripts/run_job.py
enabled = {on}
"""


class RideCase(RunJobCase):
    """Jobs that ride on the press timer, made in the test: sweep and find as plain Python steps that each write a
    marker, and pickup as the gate. Their switches are the test's own."""

    def many(self, master="true", **jobs):
        self.n += 1
        p = self.dir / f"controls_{self.n}.toml"
        tables = "".join(TABLE.format(job=j, on=on) for j, on in jobs.items())
        p.write_text(MANY.format(master=master, tables=tables), encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"JOB_CONTROLS": str(p)})
        patch.start()
        self.addCleanup(patch.stop)

    def riders(self, fail=()):
        """sweep and find ride on pickup. Each step writes its marker and prints its line, or fails when named in fail."""
        self.marks = {j: self.dir / f"{j}.ran" for j in ("sweep", "find")}
        jobs = {}
        for j, m in self.marks.items():
            code = (f"import sys; print('{j} broke'); sys.exit(4)" if j in fail else
                    f"open({str(m)!r}, 'a').write('x'); print('{j}: 2 rows')")
            jobs[j] = {"what": j, "steps": [[run_job.PY, "-c", code]], "writes_tracker": True, "timeout": 30,
                       "task": f"job-search-{j}", "when": "daily, with the press timer's first run", "ride": "pickup"}
        jobs["pickup"] = dict(run_job.JOBS["pickup"])
        jobs["diagnose"] = dict(run_job.JOBS["diagnose"])
        patch = mock.patch.dict(run_job.JOBS, jobs, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def ran(self, job):
        m = self.marks[job]
        return len(m.read_text()) if m.exists() else 0

    def write_log(self, job, text, day=None):
        d = self.logs / job
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{(day or dt.date.today()).isoformat()}.log", "a", encoding="utf-8") as f:
            f.write(text)


class OnceADayTests(RideCase):
    """sweep and find run once a day by their own log, whichever timer comes first. A failed run is tried again."""

    def test_done_today_reads_the_done_run_of_that_day(self):
        today, yday = dt.date.today(), dt.date.today() - dt.timedelta(days=1)
        self.assertIsNone(run_job.done_today("find"))
        self.write_log("find", f"\n== {today} 08:09:12 find start, pid 1\n== {today} 08:10:40 find done\n")
        self.write_log("find", f"\n== {yday} 08:45:00 find start, pid 1\n== {yday} 08:46:00 find failed\n", day=yday)
        self.assertEqual(run_job.done_today("find"), "08:10")
        self.assertEqual(run_job.done_today("find", today.isoformat()), "08:10")
        self.assertIsNone(run_job.done_today("find", yday))  # a failed run is no done run
        self.assertIsNone(run_job.done_today("sweep"))

    def test_an_old_timer_run_after_a_done_run_today_runs_nothing_and_says_so(self):
        self.many(sweep="true")
        self.riders()
        today = dt.date.today()
        self.write_log("sweep", f"\n== {today} 08:09:56 sweep start, pid 1\n== {today} 08:09:57 sweep done\n")
        code, out, err = self.main("sweep")
        self.assertEqual((code, out, err), (0, "sweep: already ran today at 08:09, nothing ran\n", ""))
        self.assertEqual(self.ran("sweep"), 0)
        log = self.log("sweep")
        self.assertIn("already: done at", log)
        self.assertEqual(log.count(" sweep start"), 1)  # no start line for a run that did nothing
        self.assertEqual(run_job.last_run("sweep"), f"{portable.day(today)} 08:09, done")

    def test_a_failed_run_today_is_tried_again_by_the_next_timer_run(self):
        self.many(sweep="true")
        self.riders(fail=("sweep",))
        self.assertNotEqual(self.main("sweep")[0], 0)
        self.assertIsNone(run_job.done_today("sweep"))
        self.riders()
        code, out, _ = self.main("sweep")
        self.assertEqual((code, out), (0, "sweep: done. sweep: 2 rows\n"))
        self.assertEqual(self.ran("sweep"), 1)
        self.assertEqual(self.main("sweep")[1], f"sweep: already ran today at {run_job.done_today('sweep')}, nothing ran\n")
        self.assertEqual(self.ran("sweep"), 1)

    def test_a_press_still_runs_after_a_done_run(self):
        self.many(sweep="true")
        self.riders()
        self.main("sweep")
        code, out, _ = self.main("sweep", "--now")
        self.assertEqual((code, out), (0, "sweep: done. sweep: 2 rows\n"))
        self.assertEqual(self.ran("sweep"), 2)

    def test_a_run_that_finds_the_job_done_once_it_holds_the_lock_stops_there(self):
        """Two timers at once: the second saw no done run, then took the lock after the first ended."""
        self.many(sweep="true")
        self.riders()
        with mock.patch.object(run_job, "done_today", side_effect=[None, "08:09"]):
            code, out, _ = self.main("sweep")
        self.assertEqual((code, out), (0, "sweep: already ran today at 08:09, nothing ran\n"))
        self.assertEqual(self.ran("sweep"), 0)
        self.assertTrue(run_job.last_run("sweep").endswith("08:09, done"), run_job.last_run("sweep"))

    def test_the_old_monday_task_stands_aside_when_this_weeks_read_is_written(self):
        """The Monday read rides on the press timer. Until his old diagnose task is paused, it runs nothing once this
        week's read is written, by whichever run came first, and runs as before when it is not."""
        self.many(diagnose="true")
        self.riders()
        rec = self.logs / "diagnose" / "latest.json"
        rec.parent.mkdir(parents=True)
        y, w, _ = dt.date.today().isocalendar()
        made = dt.datetime.now().strftime("%Y-%m-%d") + " 08:12"
        rec.write_text(json.dumps({"week": f"{y}-W{w:02d}", "made": made, "findings": []}), encoding="utf-8")
        code, out, _ = self.main("diagnose")
        self.assertEqual(code, 0)
        self.assertFalse(out.startswith("diagnose: on."), out)
        self.assertEqual(out, f"diagnose: this week's read is written already, on {portable.day(dt.date.today())} at 08:12, nothing ran\n")
        self.assertEqual(run_job.last_run("diagnose"), f"{portable.day(dt.date.today())} 08:12, done")
        rec.write_text(json.dumps({"week": "2020-W01", "made": "2020-01-01 08:00", "findings": []}), encoding="utf-8")
        self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))
        rec.write_text("not json", encoding="utf-8")
        self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))  # a record that does not read never stops it

    def due_entry(self, status, started, n=1, day=None):
        d = self.logs / "actions"
        d.mkdir(parents=True, exist_ok=True)
        day = day or dt.date.today()
        i = f"a{day:%Y%m%d}TZ{n}-diag"
        body = {"id": i, "action": "diagnose", "args": {}, "kind": "claude", "due": "diag", "status": status,
                "at": f"{day.isoformat()}T07:00:00.000Z", "started": started, "finished": "", "summary": ""}
        (d / f"{i}.json").write_text(json.dumps(body), encoding="utf-8")

    def test_the_old_monday_task_stands_aside_for_a_monday_read_the_press_timer_claimed(self):
        """The press timer's Monday read (a<day>TZ<n>-diag in logs/actions) counts as this week's read for the old
        task, done or running and not cut, before latest.json is written."""
        self.many(diagnose="true")
        self.riders()
        today = dt.date.today()
        stamp = dt.datetime.now().replace(second=0, microsecond=0) - dt.timedelta(minutes=5)
        self.due_entry("running", stamp.strftime("%Y-%m-%d %H:%M:%S"))
        code, out, _ = self.main("diagnose")
        self.assertEqual(code, 0)
        self.assertEqual(out, f"diagnose: this week's read is under way since {portable.day(stamp.date())} at "
                              f"{stamp:%H:%M}, nothing ran\n")
        self.due_entry("done", stamp.strftime("%Y-%m-%d %H:%M:%S"))
        self.assertEqual(self.main("diagnose")[1], f"diagnose: this week's read is written already, on "
                                                   f"{portable.day(stamp.date())} at {stamp:%H:%M}, nothing ran\n")
        old = (dt.datetime.now() - dt.timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S")
        self.due_entry("running", old)  # cut off: the old task runs
        self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))
        for f in (self.logs / "actions").glob("*.json"):
            f.unlink()
        last_week = today - dt.timedelta(days=today.weekday() + 7)
        self.due_entry("done", f"{last_week.isoformat()} 08:00:00", day=last_week)  # another week counts for nothing
        self.assertTrue(self.main("diagnose")[1].startswith("diagnose: on."))


class WeekDoneTests(RideCase):
    """run_job._week_done takes the day it reads the week of, today by default, so the timers' missed days and a test
    read a week that is not this one (T27 session 4, A5). His own week of 9 Nov: no run on the Monday, and the read
    caught up on Tuesday 10 Nov at 10:03."""

    due_entry = OnceADayTests.due_entry

    def test_the_week_is_the_one_of_the_day_given(self):
        self.riders()
        rec = self.logs / "diagnose" / "latest.json"
        rec.parent.mkdir(parents=True)
        rec.write_text(json.dumps({"week": "2026-W46", "made": "2026-11-10 10:03", "findings": []}), encoding="utf-8")
        self.assertEqual(run_job._week_done("diagnose", dt.date(2026, 11, 14)), ("2026-11-10 10:03", "written"))
        self.assertEqual(run_job._week_done("diagnose", dt.date(2026, 11, 9)), ("2026-11-10 10:03", "written"))
        self.assertIsNone(run_job._week_done("diagnose", dt.date(2026, 11, 16)))  # the next week has no read yet
        self.assertIsNone(run_job._week_done("diagnose", dt.date(2026, 11, 8)))  # nor the week before
        self.assertIsNone(run_job._week_done("sweep", dt.date(2026, 11, 14)))  # a job with no week record
        rec.unlink()
        self.due_entry("done", "2026-11-09 08:09:00", day=dt.date(2026, 11, 9))
        self.assertEqual(run_job._week_done("diagnose", dt.date(2026, 11, 14)), ("2026-11-09 08:09", "written"))
        self.assertIsNone(run_job._week_done("diagnose", dt.date(2026, 11, 16)))
        self.assertEqual(run_job._week_due_line("diagnose", dt.date(2026, 11, 13)), ("2026-11-09 08:09", "written"))

    def test_with_no_day_it_reads_this_week(self):
        self.riders()
        rec = self.logs / "diagnose" / "latest.json"
        rec.parent.mkdir(parents=True)
        y, w, _ = dt.date.today().isocalendar()
        rec.write_text(json.dumps({"week": f"{y}-W{w:02d}", "made": f"{dt.date.today()} 08:12", "findings": []}), encoding="utf-8")
        self.assertEqual(run_job._week_done("diagnose"), (f"{dt.date.today()} 08:12", "written"))
        self.assertEqual(run_job._week_done("diagnose", dt.date.today()), run_job._week_done("diagnose"))


class DailyTests(RideCase):
    """run_job.py daily: each riding job with steps, sweep then find, once a day by its own log."""

    def test_daily_runs_sweep_then_find_once_a_day(self):
        self.many(sweep="true", find="true")
        self.riders()
        code, out, _ = self.main("daily")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.ran("sweep"), self.ran("find")), (1, 1))
        self.assertLess(out.index("sweep: done."), out.index("find: done."))
        self.assertIsNotNone(run_job.done_today("sweep"))
        self.assertIsNotNone(run_job.done_today("find"))
        self.assertEqual(self.main("daily")[0], 0)
        self.assertEqual((self.ran("sweep"), self.ran("find")), (1, 1))

    def test_daily_runs_nothing_when_pause_all_is_on(self):
        self.many(master="false", sweep="true", find="true")
        self.riders()
        code, out, _ = self.main("daily")
        self.assertEqual((code, out.strip().splitlines()[-1]), (0, "daily: off (schedule.enabled is false), nothing ran"))
        self.assertEqual((self.ran("sweep"), self.ran("find")), (0, 0))

    def test_daily_keeps_each_jobs_own_switch(self):
        self.many(sweep="false", find="true")
        self.riders()
        self.main("daily")
        self.assertEqual((self.ran("sweep"), self.ran("find")), (0, 1))

    def test_daily_runs_only_from_the_main_folder(self):
        self.many(sweep="true", find="true")
        self.riders()
        with mock.patch.object(run_job, "main_folder", return_value=(False, "x is a worktree")):
            code, _, err = self.main("daily")
        self.assertEqual(code, 1)
        self.assertIn("x is a worktree", err)
        self.assertEqual((self.ran("sweep"), self.ran("find")), (0, 0))

    def test_a_failed_sweep_does_not_stop_the_find(self):
        self.many(sweep="true", find="true")
        self.riders(fail=("sweep",))
        code, _, _ = self.main("daily")
        self.assertNotEqual(code, 0)
        self.assertEqual(self.ran("find"), 1)

    def test_daily_due_names_the_jobs_on_and_not_done_today(self):
        self.many(sweep="true", find="true")
        self.riders()
        self.assertEqual(run_job.daily_due(), ["sweep", "find"])
        self.main("sweep")
        self.assertEqual(run_job.daily_due(), ["find"])
        self.many(sweep="true", find="false")
        self.assertEqual(run_job.daily_due(), [])
        self.many(master="false", sweep="true", find="true")
        self.assertEqual(run_job.daily_due(), [])


class GateTests(RideCase):
    """run_job.py pickup starts the daily jobs detached, before its own switch and lease checks, and
    prints exactly one line in the form it always had, since his live press timer's instructions read that line."""

    def gate(self):
        """(exit code, the one line), with whether the gate started the daily jobs kept in self.started."""
        self.spawn.reset_mock()
        code, out, err = self.main("pickup")
        lines = (out + err).splitlines()
        self.assertEqual(len(lines), 1, out + err)
        self.started = self.spawn.called
        return code, lines[0]

    def test_every_branch_prints_one_line_of_its_old_form_and_starts_the_daily_jobs_when_due(self):
        self.riders()
        cases = []
        self.many(sweep="true", find="true", pickup="true")
        cases.append(("on", self.gate(), self.started, True, (0, "pickup: on. Follow the steps in scripts/run_action.py, section Pickup.")))
        self.many(sweep="true", find="true", pickup="false")
        cases.append(("off", self.gate(), self.started, True, (0, "pickup: off (schedule.pickup.enabled is false), nothing ran")))
        self.many(master="false", sweep="true", find="true", pickup="true")
        cases.append(("paused", self.gate(), self.started, False, (0, "pickup: off (schedule.enabled is false), nothing ran")))
        self.many(sweep="true", find="true", pickup="true")
        with mock.patch.object(run_job, "main_folder", return_value=(False, "x is a worktree")):
            cases.append(("refused", self.gate(), self.started, False, (1, "pickup: refused, x is a worktree")))
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(self.dir / "missing.toml")}):
            code, line = self.gate()
            cases.append(("broken", (code, line), self.started, False, (1, line if line.startswith("pickup: refused, ") else "?")))
        held = run_job.take_lock("pickup")
        try:
            cases.append(("locked", self.gate(), self.started, True, (0, "pickup: another run is still going, skipped")))
        finally:
            portable.unlock(held)
            held.close()
        run_job.take_lease("apply", "/tmp/F1")
        cases.append(("leased", self.gate(), self.started, True, (0, "pickup: another run is still going, skipped")))
        run_job.give_lease("apply", "/tmp/F1")
        with mock.patch.object(run_job, "session_open", return_value=(True, "session 12 is busy")):
            code, line = self.gate()
        cases.append(("open", (code, line), self.started, True,
                      (0, "pickup: on. Follow the steps in scripts/run_action.py, section Pickup.")))
        self.assertEqual(len(cases), 8)
        for name, got, started, starts, want in cases:
            with self.subTest(branch=name):
                self.assertEqual(got, want)
                self.assertEqual(started, starts)
        self.assertEqual(self.ran("sweep") + self.ran("find"), 0)  # the gate never runs them itself

    def test_the_gate_starts_nothing_when_both_ran_today(self):
        self.many(sweep="true", find="true", pickup="true")
        self.riders()
        self.main("daily")
        self.gate()
        self.spawn.assert_not_called()
        self.assertIn("pickup on", self.log("pickup"))

    def test_the_gate_logs_that_it_started_them(self):
        self.many(sweep="true", find="true", pickup="true")
        self.riders()
        self.gate()
        argv = self.spawn.call_args[0][0]
        self.assertEqual(argv[-1], "daily")
        self.assertIn("started the daily jobs (sweep, find), pid 4242", self.log("pickup"))
        self.assertTrue(run_job.last_run("pickup").endswith(", started, with no end on record"), run_job.last_run("pickup"))

    def test_a_spawn_that_fails_is_logged_and_the_gate_goes_on(self):
        self.many(sweep="true", find="true", pickup="true")
        self.riders()
        self.spawn.side_effect = OSError("no python")
        self.assertEqual(self.gate(), (0, "pickup: on. Follow the steps in scripts/run_action.py, section Pickup."))
        self.assertIn("the daily jobs did not start: no python", self.log("pickup"))

    @unittest.skipIf(portable.WINDOWS, "the process group test reads os.getpgid, which Windows has not")
    def test_the_daily_run_is_detached_and_the_gate_does_not_wait_for_it(self):
        """A command a timed session runs is cut at 2 minutes, and the find takes about 90 s. So the gate returns at
        once, and the run it started lives in a session of its own, with its output in its own log."""
        self.many(sweep="true", find="true", pickup="true")
        self.riders()
        done = self.dir / "child.done"
        child = [sys.executable, "-c", "import os, time; print('child', os.getpgid(0)); time.sleep(1.5); "
                                       f"open({str(done)!r}, 'w').write('ok')"]
        with mock.patch.object(run_job, "_spawn", RideCase._real_spawn), \
                mock.patch.object(run_job, "_daily_argv", return_value=child):
            start = time.monotonic()
            code, line = self.gate()
            took = time.monotonic() - start
        self.assertEqual(code, 0)
        self.assertLess(took, 1.2)
        self.assertFalse(done.exists())
        for _ in range(100):
            if done.exists():
                break
            time.sleep(0.1)
        self.assertTrue(done.exists(), "the detached run did not finish")
        out = (self.logs / "daily" / f"{dt.date.today().isoformat()}.log").read_text(encoding="utf-8")
        group = int(out.split("child ", 1)[1].split()[0])
        self.assertNotEqual(group, os.getpgid(0))


RideCase._real_spawn = staticmethod(run_job._spawn)


class ModelTests(RunJobCase):
    """A timed run logs the model it runs on, so the page shows it from the run itself."""

    def test_model_appends_one_line_and_last_model_reads_the_newest(self):
        self.assertIsNone(run_job.last_model("pickup"))
        old = self.logs / "pickup" / "2026-11-01.log"
        old.parent.mkdir(parents=True)
        old.write_text("model: Opus 5.5, at 2026-11-01 08:09:10\n", encoding="utf-8")
        self.assertEqual(run_job.last_model("pickup"), {"model": "Opus 5.5", "at": "2026-11-01 08:09:10"})
        code, out, _ = self.main("model", "pickup", "Claude", "Sonnet", "4.5")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("\n"), 1)
        line = self.log("pickup").strip().splitlines()[-1]
        self.assertRegex(line, r"^model: Claude Sonnet 4\.5, at \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        self.assertEqual(run_job.last_model("pickup")["model"], "Claude Sonnet 4.5")

    def test_a_model_line_leaves_the_last_run_as_it_was(self):
        today = dt.date.today()
        self.write = self.logs / "pickup" / f"{today}.log"
        self.write.parent.mkdir(parents=True)
        self.write.write_text(f"\n== {today} 08:09:56 pickup start, pid 1\n== {today} 08:09:56 pickup on, its session follows x\n",
                              encoding="utf-8")
        self.main("model", "pickup", "==", "Sonnet")
        self.assertEqual(run_job.last_run("pickup"), f"{portable.day(today)} 08:09, started, with no end on record")
        self.assertFalse(self.write.read_text(encoding="utf-8").splitlines()[-1].startswith("=="))
        self.assertTrue(run_job.last_line("pickup").endswith("pickup on, its session follows x"))

    def test_bad_model_lines_exit_2(self):
        for args in (["model"], ["model", "pickup"], ["model", "nope", "Sonnet"], ["model", "pickup", " "]):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args)[0], 2)

    def test_another_model_is_read_by_its_family_word_and_no_line_is_no_proof(self):
        """Interface 5 of T27 session 5: runs name their model as Opus 5.5, Claude Opus 5.5 and Opus 5.5
        (claude-opus-5-5), so other_model matches on the family word against the model the task sentence asks for."""
        self.assertEqual(run_job.other_model("pickup"), "")
        log = self.logs / "pickup" / "2026-11-14.log"
        log.parent.mkdir(parents=True)
        with mock.patch.dict(run_job.JOBS["pickup"], {"model": "Sonnet"}):
            for name, other in (("Opus 5.5", True), ("Claude Opus 5.5", True), ("Opus 5.5 (claude-opus-5-5)", True),
                                ("claude sonnet 4.5", False), ("SONNET", False), ("its default model", False)):
                with self.subTest(model=name):
                    log.write_text(f"model: {name}, at 2026-11-14 17:09:46\n", encoding="utf-8")
                    self.assertEqual(run_job.other_model("pickup"), name if other else "")
        self.assertEqual((run_job.family("Opus 5.5 (claude-opus-5-5)"), run_job.family("opusx"), run_job.family(None)), ("opus", "", ""))

    def test_jobs_state_carries_ride_and_model(self):
        self.controls(job="pickup")
        self.main("model", "pickup", "Sonnet")
        rows = {j["job"]: j for j in run_job.jobs_state()}
        self.assertEqual(rows["pickup"]["model"]["model"], "Sonnet")
        self.assertIsNone(rows["sweep"]["model"])
        self.assertEqual({j: rows[j]["ride"] for j in rows},
                         {"sweep": "pickup", "find": "pickup", "apply": "pickup", "pickup": "", "diagnose": "pickup",
                          "replies": "pickup"})


class RideTests(RunJobCase):
    """The shared interface: which jobs ride on the press timer, when each runs, and what task prints for one."""

    def test_the_jobs_that_ride_and_when_they_run(self):
        want = {"sweep": "daily, with the press timer's first run", "find": "daily, with the press timer's first run",
                "replies": "daily after 07:00, with the press timer", "diagnose": "weekly on Monday, with the press timer",
                "apply": "with each run of the press timer"}
        for job, when in want.items():
            with self.subTest(job=job):
                self.assertEqual(run_job.JOBS[job]["ride"], "pickup")
                self.assertEqual(run_job.JOBS[job]["when"], when)
        self.assertNotIn("ride", run_job.JOBS["pickup"])

    def test_the_press_timer_says_all_it_runs_by_the_names_the_page_shows(self):
        """F5 of the check before the merge of T27 session 5: it named the daily tidy, the morning mail read and the Monday
        read, where the page says Mark no response, Read my mail and Weekly read. Each job that rides on it goes by the
        one name the page shows (map_work.JOB_NAMES), with when it runs, and each press by its name on the page
        (config/page_words.toml), as the switch of the press timer names them."""
        import map_work
        import page_words
        what = run_job.JOBS["pickup"]["what"]
        self.assertEqual(page_words.reword(what), what)
        self.assertIn("Prepare me, Read my mail now, Run the weekly read now and Write new advice", what)
        names = map_work.JOB_NAMES
        for part in (f"{names['sweep']} and {names['find']} once a day", f"{names['replies']} each morning",
                     f"the {names['diagnose'].lower()} each Monday", f"{names['apply']} when that switch is on"):
            with self.subTest(part=part):
                self.assertIn(part, what)
        for old in ("daily tidy", "morning mail read", "Monday read", "the find once"):
            with self.subTest(old=old):
                self.assertNotIn(old.lower(), what.lower())

    def test_task_on_a_riding_job_says_it_needs_no_task_and_exits_1(self):
        for job in ("sweep", "find", "replies", "diagnose", "apply"):
            with self.subTest(job=job):
                code, out, err = self.main("task", job)
                self.assertEqual(code, 1)
                self.assertEqual((out + err).count("\n"), 1)
                self.assertIn("press timer", out + err)
                self.assertIn("no task of its own", out + err)
                self.assertNotIn("Create a local scheduled task", out + err)
        code, out, _ = self.main("task", "pickup")
        self.assertEqual(code, 0)
        self.assertIn("named job-search-pickup", out)


class UsesTests(unittest.TestCase):
    """What a run of each job uses of the Claude plan, from the closed list of scripts/usage_facts.py (plan B5)."""

    def test_each_job_names_what_it_uses_and_steps_of_plain_python_use_no_claude(self):
        import usage_facts
        self.assertEqual({j: s["uses"] for j, s in run_job.JOBS.items()},
                         {"sweep": "none", "find": "none", "apply": "short", "pickup": "short", "diagnose": "long",
                          "replies": "long"})
        for job, spec in run_job.JOBS.items():
            with self.subTest(job=job):
                self.assertIn(spec["uses"], usage_facts.USES)
                self.assertEqual(spec["uses"] == "none", bool(spec["steps"]) and not spec.get("follow"))


class CommitTests(RideCase):
    """daily commits the tracker rows its own runs added, in a temp git repo, never the real one."""

    def setUp(self):
        super().setUp()
        self.repo = self.dir / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.xlsx = self.repo / "job_search_tracker.xlsx"
        self.xlsx.write_bytes(b"rows 1")
        (self.repo / "other.txt").write_text("a", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        state = mock.patch.object(run_job, "_tracker_state", RideCase._real_state)
        root = mock.patch.object(run_job, "ROOT", self.repo)
        for p in (state, root):
            p.start()
            self.addCleanup(p.stop)

    def git(self, *args):
        r = run_job.subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def writers(self):
        """sweep and find that each add a row to the repo's tracker and print their line."""
        self.riders()
        for j in ("sweep", "find"):
            run_job.JOBS[j]["steps"] = [[run_job.PY, "-c", f"open('job_search_tracker.xlsx', 'ab').write(b' {j}'); print('{j}: 1 new row')"]]

    def test_daily_commits_its_own_rows_by_path_with_a_plain_message(self):
        self.many(sweep="true", find="true")
        self.writers()
        (self.repo / "other.txt").write_text("his edit", encoding="utf-8")
        code, out, _ = self.main("daily")
        self.assertEqual(code, 0, out)
        msg = self.git("log", "-1", "--format=%s")
        self.assertEqual(msg.strip(), f"The daily jobs of {portable.day(dt.date.today())}: sweep: 1 new row. find: 1 new row.")
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), ["job_search_tracker.xlsx"])
        self.assertEqual(self.git("status", "--porcelain").split(), ["M", "other.txt"])  # his own edit stays his
        self.assertIn("tracker: committed", self.log("find"))
        self.assertTrue(run_job.last_run("find").endswith(", done"))

    def test_no_commit_when_the_tracker_had_changes_before(self):
        self.many(sweep="true", find="true")
        self.writers()
        self.xlsx.write_bytes(b"rows 1 his")
        code, out, _ = self.main("daily")
        self.assertEqual(code, 0)
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "first")
        self.assertIn("left for the next chat", out)

    def test_no_commit_when_the_runs_changed_nothing(self):
        self.many(sweep="true", find="true")
        self.riders()
        self.main("daily")
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "first")

    def test_a_git_failure_is_logged_and_leaves_the_rows_for_the_next_chat(self):
        self.many(sweep="true", find="true")
        self.writers()
        lock = self.repo / ".git" / "index.lock"
        lock.write_text("", encoding="utf-8")
        try:
            code, out, _ = self.main("daily")
        finally:
            lock.unlink()
        self.assertEqual(code, 0)
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "first")
        self.assertIn("the commit failed", out)
        self.assertIn("the commit failed", self.log("find"))
        self.assertIn("job_search_tracker.xlsx", self.git("status", "--porcelain"))

    def test_rows_another_run_committed_first_are_said_so(self):
        """The breaker of session 2 of T27 (breaker-3, the log half): the Pickup steps may commit the tracker while the
        daily run works. git commit then finds nothing, and the log said the rows were left for the next chat, which
        was false: they were in a commit already."""
        self.many(sweep="true", find="true")
        self.riders()
        commit = ("import subprocess; open('job_search_tracker.xlsx', 'ab').write(b' {j}'); "
                  "subprocess.run(['git', 'commit', '-q', '-m', 'pickup of {j}', '--', 'job_search_tracker.xlsx']); "
                  "print('{j}: 1 new row')")
        for j in ("sweep", "find"):
            run_job.JOBS[j]["steps"] = [[run_job.PY, "-c", commit.format(j=j)]]
        code, out, _ = self.main("daily")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "pickup of find")
        self.assertNotIn("left for the next chat", out)
        self.assertIn("another run already committed", out)
        self.assertIn("another run already committed", self.log("find"))

    def test_a_merge_in_progress_is_left_alone(self):
        self.many(sweep="true", find="true")
        self.writers()
        self.git("checkout", "-q", "-b", "side")
        (self.repo / "other.txt").write_text("side", encoding="utf-8")
        self.git("commit", "-q", "-am", "side")
        self.git("checkout", "-q", "main")
        (self.repo / "other.txt").write_text("main", encoding="utf-8")
        self.git("commit", "-q", "-am", "main")
        run_job.subprocess.run(["git", "-C", str(self.repo), "merge", "-q", "side"], capture_output=True)
        code, out, _ = self.main("daily")
        self.assertEqual(code, 0)
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "main")
        self.assertIn("the commit failed", out)

    def test_an_old_timer_run_commits_its_own_rows_too(self):
        self.many(find="true")
        self.writers()
        code, out, _ = self.main("find")
        self.assertEqual((code, out), (0, "find: done. find: 1 new row\n"))  # its one line, as the old task replies with
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(),
                         f"The daily jobs of {portable.day(dt.date.today())}: find: 1 new row.")

    def test_a_press_commits_nothing_since_the_pickup_steps_commit_what_a_press_changed(self):
        self.many(find="true")
        self.writers()
        self.main("find", "--now")
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "first")


class MadeTests(RunJobCase):
    """Interface 2 of T27 session 5: the day each timer was made lives in config/timers.toml, a record of the owner's,
    never in the code. run_job.py made <job> writes it there, and a kit ships the file with no day in it. Every file
    here is a temp copy, read through JOB_TIMERS."""

    HEAD = ("# The day each timer was made. Read by: scripts/run_job.py\n"
            "# A second line of comment, kept as it is.\n")
    EVERY = "every 12 hours from 08:00 to 20:00"

    def timers(self, body):
        p = self.dir / "timers.toml"
        p.write_text(self.HEAD + body, encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"JOB_TIMERS": str(p)})
        patch.start()
        self.addCleanup(patch.stop)
        jobs = mock.patch.dict(run_job.JOBS["pickup"])  # the day made writes reaches JOBS too, and leaves with the test
        jobs.start()
        self.addCleanup(jobs.stop)
        run_job.JOBS["pickup"].pop("made", None)
        run_job.JOBS["pickup"]["every"] = self.EVERY  # the time its switch asks for, the test's own
        return p

    def test_the_made_days_are_read_from_the_file_and_none_is_in_the_code(self):
        p = self.timers('[made]\nsweep = "2026-10-29"\npickup = "2026-11-04"\n')
        self.assertEqual(run_job.made_days(p), ({"sweep": "2026-10-29", "pickup": "2026-11-04"}, ""))
        self.assertNotRegex((run_job.ROOT / "scripts" / "run_job.py").read_text(encoding="utf-8"), r'"made": "\d')
        self.assertEqual(run_job.TIMERS, run_job.ROOT / "config" / "timers.toml")

    def test_a_file_that_does_not_read_gives_no_made_day_and_says_why(self):
        for body, said in (("[made\npickup = 1\n", "does not parse"), ('[made]\npickup = "4 Nov"\n', "pickup"),
                           ('[made]\nnope = "2026-11-04"\n', "nope")):
            with self.subTest(body=body):
                p = self.timers(body)
                days, problem = run_job.made_days(p)
                self.assertNotIn("pickup", days)
                self.assertIn(said, problem)
        days, problem = run_job.made_days(self.dir / "gone.toml")
        self.assertEqual(days, {})
        self.assertIn("not found", problem)

    def test_made_writes_the_day_and_keeps_every_other_line(self):
        p = self.timers('[made]\nsweep = "2026-10-29"  # its old task\n\n[other]\nx = 1\n')
        code, out, _ = self.main("made", "pickup", "2026-11-04")
        self.assertEqual(code, 0)
        self.assertEqual(out, f"pickup: made on 4 Nov, {self.EVERY}, written in config/timers.toml. Commit that file by path.\n")
        text = p.read_text(encoding="utf-8")
        self.assertEqual(text, self.HEAD + '[made]\nsweep = "2026-10-29"  # its old task\npickup = "2026-11-04"\n\n[other]\nx = 1\n'
                         f'\n[every]\npickup = "{self.EVERY}"\n')
        self.assertEqual((run_job.JOBS["pickup"]["made"], run_job.JOBS["pickup"]["when"]), ("2026-11-04", self.EVERY))
        run_job.JOBS["pickup"]["every"] = "every 3 hours from 08:00 to 22:00"  # a new time, as Set it up for me gives the task
        code, out, _ = self.main("made", "pickup", "2026-11-05")
        self.assertEqual(code, 0)
        text = p.read_text(encoding="utf-8")
        self.assertEqual((text.count("pickup ="), text.count("[every]")), (2, 1))
        self.assertIn('pickup = "2026-11-05"', text)
        self.assertIn('pickup = "every 3 hours from 08:00 to 22:00"', text)
        code, out, _ = self.main("made", "pickup", "2026-11-05")
        self.assertEqual((code, out), (0, "pickup: made on 5 Nov, every 3 hours from 08:00 to 22:00 already, nothing changed.\n"))
        run_job.JOBS["pickup"]["every"] = ""  # a time that does not read: no record of a time the task may not hold
        self.copied({}, hand={"schedule.pickup.every": "twice a day"})  # only a hand edit leaves it, since set refuses it
        code, out, err = self.main("made", "pickup", "2026-11-05")
        self.assertEqual(code, 1)
        self.assertIn("every N hours from HH:MM to HH:MM", err)

    def test_made_takes_today_by_default(self):
        p = self.timers("[made]\n")
        self.assertEqual(self.main("made", "pickup")[0], 0)
        self.assertIn(f'pickup = "{dt.date.today().isoformat()}"', p.read_text(encoding="utf-8"))

    def test_made_refuses_a_riding_job_a_day_ahead_an_unknown_job_and_a_broken_file(self):
        p = self.timers("[made]\n")
        code, out, err = self.main("made", "sweep")
        self.assertEqual(code, 1)
        self.assertIn("rides on the press timer", out + err)
        ahead = (dt.date.today() + dt.timedelta(days=1)).isoformat()
        self.assertEqual(self.main("made", "pickup", ahead)[0], 1)
        for args in (["made"], ["made", "nope"], ["made", "pickup", "4 Nov"], ["made", "pickup", "2026-11-04", "x"]):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args)[0], 2)
        self.assertEqual(p.read_text(encoding="utf-8"), self.HEAD + "[made]\n")  # nothing refused was written
        p.write_text("[made\n", encoding="utf-8")
        code, out, err = self.main("made", "pickup", "2026-11-04")
        self.assertEqual(code, 1)
        self.assertIn("does not parse", out + err)
        self.assertEqual(p.read_text(encoding="utf-8"), "[made\n")


class EveryTests(RunJobCase):
    """Interface 3 of T27 session 5: how often the press timer runs is the switch schedule.pickup.every, read at load,
    never a line of code, so a kit's choice of twice a day lives in its own file. The task's sentence asks for the
    switch's time. Once the timer is made, the time it runs on is the time of [every] in config/timers.toml it was made
    with, so the page never says a time the app's task does not hold, and a new time waits for Set it up for me in a
    chat in the Claude app (retime). Every file here is a temp copy."""

    TWICE, OFTEN = "every 12 hours from 08:00 to 20:00", "every 3 hours from 08:00 to 22:00"

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(run_job.JOBS["pickup"])
        p.start()
        self.addCleanup(p.stop)

    def load(self, every, made=None, made_with=None, hand=False):
        """The press timer's switch at every on a copy, a timers file with its made day and the time it was made with,
        and JOBS read again from both, as at load. Returns what _load_timers returns. A time the switch refuses (hand)
        is written as a hand edit leaves it, since set and the Settings tab take only its two times."""
        said = {"schedule.pickup.every": every}
        self.copied({"schedule.enabled": True, "schedule.pickup.enabled": True, **({} if hand else said)}, hand=said if hand else None)
        t = self.dir / f"timers_{self.n}.toml"
        t.write_text("[made]\n" + (f'pickup = "{made}"\n' if made else "") + "\n[every]\n"
                     + (f'pickup = "{made_with}"\n' if made_with else ""), encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"JOB_TIMERS": str(t)})
        patch.start()
        self.addCleanup(patch.stop)
        run_job.JOBS["pickup"].pop("made", None)
        return run_job._load_timers()

    def test_the_switch_gives_the_time_until_the_timer_is_made(self):
        self.assertEqual(self.load(self.TWICE), ("", ""))
        self.assertEqual((run_job.JOBS["pickup"]["when"], run_job.JOBS["pickup"]["every"]), (self.TWICE, self.TWICE))
        self.assertEqual(run_job.retime(), "")
        self.assertIn(f"runs only on this computer, {self.TWICE}, in the folder", run_job.task("pickup"))
        code, out, _ = self.main("task", "pickup")
        self.assertEqual(code, 0)
        self.assertIn(self.TWICE, out)

    def test_a_made_timer_keeps_the_time_it_was_made_with_and_a_new_time_waits(self):
        self.load(self.TWICE, made="2026-11-04", made_with=self.OFTEN)
        self.assertEqual(run_job.JOBS["pickup"]["when"], self.OFTEN)  # the time the app's task holds
        self.assertEqual(run_job.timer_text("pickup"), f"Desktop scheduled task job-search-pickup, {self.OFTEN}")
        self.assertEqual(run_job.retime(), self.TWICE)
        self.assertEqual({j["job"]: j["retime"] for j in run_job.jobs_state()},
                         {j: (self.TWICE if j == "pickup" else "") for j in run_job.JOBS})  # so the page can offer the press
        self.assertIn(self.TWICE, run_job.task("pickup"))  # the sentence asks for the new time
        self.load(self.OFTEN, made="2026-11-04", made_with=self.OFTEN)
        self.assertEqual(run_job.retime(), "")
        self.load(self.TWICE, made="2026-11-04")  # a timer made before its time was on record reads its switch
        self.assertEqual((run_job.JOBS["pickup"]["when"], run_job.retime()), (self.TWICE, ""))
        self.load(self.TWICE, made_with=self.OFTEN)  # a time on record with no made day is no timer
        self.assertEqual((run_job.JOBS["pickup"]["when"], run_job.retime()), (self.TWICE, ""))

    def test_a_time_that_does_not_read_is_refused_and_the_gate_keeps_its_one_line(self):
        for bad in ("twice a day", "every 0 hours from 08:00 to 20:00", "every 3 hours from 22:00 to 08:00",
                    "every 3 hours", "every 3 hours from 08:00 to 25:00", "every 3 hours from 08:61 to 20:00"):
            with self.subTest(bad=bad):
                made_problem, problem = self.load(bad, hand=True)
                self.assertEqual(made_problem, "")
                self.assertIn("schedule.pickup.every", problem)
                self.assertEqual(run_job.JOBS["pickup"]["when"], "")
                code, out, err = self.main("task", "pickup")
                self.assertEqual((code, out), (1, ""))
                self.assertIn("every N hours from HH:MM to HH:MM", err) if bad in ("twice a day", "every 3 hours") else None
                self.assertNotIn("Create a local scheduled task", err)
                self.assertIn("at a time its switch does not give yet", run_job.task("pickup"))  # a card says why
                code, out, err = self.main("pickup")
                self.assertEqual((code, (out + err).count("\n")), (0, 1))
                self.assertTrue(out.startswith("pickup: on."), out)

    def test_a_switch_file_that_does_not_read_stops_nothing_at_load(self):
        bad = self.dir / "broken.toml"
        bad.write_text("[schedule\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(bad)}):
            _, problem = run_job._load_timers()
            self.assertIn("does not parse", problem)
            code, out, err = self.main("pickup")
        self.assertEqual(code, 1)
        self.assertEqual((out + err).count("\n"), 1)
        self.assertIn("pickup: refused", err)

    def test_a_new_time_for_a_timer_made_before_keeps_the_day_it_was_made(self):
        """Set it up for me runs made again once it gave a made timer its new time. A new time is no new timer, so the day
        it was made stays, and with it what counts from that day: the missed days and the measures of its runs."""
        self.load(self.TWICE, made="2026-11-04", made_with=self.OFTEN)
        code, out, _ = self.main("made", "pickup")
        self.assertEqual(code, 0)
        self.assertEqual(out, f"pickup: made on 4 Nov, {self.TWICE}, written in config/timers.toml. Commit that file by path.\n")
        import tomllib
        held = tomllib.loads(Path(os.environ["JOB_TIMERS"]).read_text(encoding="utf-8"))
        self.assertEqual(held, {"made": {"pickup": "2026-11-04"}, "every": {"pickup": self.TWICE}})
        self.assertEqual((run_job.JOBS["pickup"]["made"], run_job.JOBS["pickup"]["when"], run_job.retime()),
                         ("2026-11-04", self.TWICE, ""))
        code, out, _ = self.main("made", "pickup", "2026-11-10")  # a day he names is written as he names it
        self.assertEqual((code, run_job.JOBS["pickup"]["made"]), (0, "2026-11-10"))

    def test_both_times_a_kit_offers_read_in_full(self):
        for when in (self.OFTEN, self.TWICE):
            with self.subTest(when=when):
                self.assertEqual(run_job.every_problem(when), "")


class OnTests(RunJobCase):
    """K1 and interface 1 of T27 session 5: run_job.py on <job> turns on the switches a timer's yes turns on, through the
    code controls.py set runs, each change counted in config/map_handled.json beside the switches. For the press timer
    that is its own switch and the switch of each job that rides on it, but the mail read, which waits for its own yes
    once Gmail is linked. It never touches Pause all. Every switch here is on a temp copy."""

    RIDERS = ("sweep", "find", "apply", "diagnose")

    def off(self, paused=False):
        """A copy of the switches with every job off, and Pause all as asked."""
        return self.copied(dict({f"schedule.{j}.enabled": False for j in run_job.JOBS}, **{"schedule.enabled": not paused}))

    def on_now(self):
        import controls
        controls._load.cache_clear()
        return {j: controls.get(f"schedule.{j}.enabled", bool) for j in run_job.JOBS}

    def test_on_pickup_turns_on_the_press_timer_and_each_job_that_rides_on_it_but_the_mail_read(self):
        p = self.off()
        self.assertEqual(run_job.yes_switches("pickup"), ["schedule.pickup.enabled"] + [f"schedule.{j}.enabled" for j in self.RIDERS])
        code, out, err = self.main("on", "pickup")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.count("\n"), 1)
        self.assertIn("The press timer, Mark no response, Find roles, Apply what you saved and Weekly read are on now.", out)
        self.assertEqual(self.on_now(), {j: j != "replies" for j in run_job.JOBS})
        for job in ("pickup",) + self.RIDERS:
            with self.subTest(job=job):
                self.assertEqual(run_job.switched_on(job), (True, ""))
        handled = json.loads((p.parent / "map_handled.json").read_text(encoding="utf-8"))["switches"]
        self.assertEqual(sorted(handled), sorted(run_job.yes_switches("pickup")))
        self.assertTrue(all(h["gen"] == 1 and h["value"] == "true" for h in handled.values()))
        code, out, _ = self.main("on", "pickup")  # again: nothing changes, and it says so
        self.assertEqual(code, 0)
        self.assertIn("already on", out)
        self.assertEqual(json.loads((p.parent / "map_handled.json").read_text(encoding="utf-8"))["switches"], handled)

    def test_on_another_job_turns_on_its_own_switch_alone_and_pause_all_stays(self):
        self.off(paused=True)
        code, out, _ = self.main("on", "replies")
        self.assertEqual(code, 0)
        self.assertEqual(self.on_now(), {j: j == "replies" for j in run_job.JOBS})
        self.assertIn("Read my mail is on now.", out)
        self.assertIn("Pause all is on, so it runs only once Pause all is off.", out)
        import controls
        self.assertIs(controls.get("schedule.enabled", bool), False)

    def test_on_refuses_an_unknown_job_and_says_a_switch_file_that_does_not_read(self):
        self.off()
        for args in (["on"], ["on", "nope"], ["on", "pickup", "x"]):
            with self.subTest(args=args):
                self.assertEqual(self.main(*args)[0], 2)
        self.assertEqual(self.on_now(), {j: False for j in run_job.JOBS})
        bad = self.dir / "broken.toml"
        bad.write_text("[schedule\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"JOB_CONTROLS": str(bad)}):
            code, out, err = self.main("on", "pickup")
        self.assertEqual(code, 1)
        self.assertIn("does not parse", err)

    def test_set_it_up_for_me_makes_the_timer_then_turns_its_switches_on_and_records_its_day(self):
        """The press Set it up for me (make-timer of config/actions.toml): the task as the sentence says, in auto mode,
        a task already listed only given its new time, then on and made, and the four files they change committed."""
        import tomllib
        acts = {a["id"]: a for a in tomllib.loads((run_job.ROOT / "config" / "actions.toml").read_text(encoding="utf-8"))["action"]}
        act = acts["make-timer"]
        self.assertEqual(act["label"], "Set it up for me")
        prompt = act["prompt"]
        for part in ("python3 scripts/run_job.py task {job}", "in auto mode", "already listed", "change only its time",
                     "python3 scripts/run_job.py on {job}", "python3 scripts/run_job.py made {job}", "{job}-task",
                     "config/controls.toml", "config/map_handled.json", "config/timers.toml", "config/setup.toml",
                     "Press it again from a session in the Claude app."):
            with self.subTest(part=part):
                self.assertIn(part, prompt)
        for gone in ("JOBS of scripts/run_job.py", "Accept edits", "Run now"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, prompt)
        self.assertLess(prompt.index("task {job}"), prompt.index("on {job}"))
        self.assertLess(prompt.index("on {job}"), prompt.index("made {job}"))
        self.assertIn("in auto mode", run_job.task("pickup"))
        self.assertFalse(act["timer_ok"])


class RunningTests(RunJobCase):
    """F1 of T27 session 5: a press timer run that still runs read started, with no end on record, as a run that died
    does. A live lease that a timed run took on the run's day, at or after its on minute, is the proof that it still
    runs. A chat's lease never is, and a run that died reads started once its lease runs out."""

    def handed(self):
        d = self.logs / "pickup"
        d.mkdir(parents=True, exist_ok=True)
        today = dt.date.today().isoformat()
        (d / f"{today}.log").write_text(f"\n== {today} 00:00:01 pickup start, pid 1\n"
                                        f"== {today} 00:00:01 pickup on, its session follows x\n", encoding="utf-8")
        return portable.day(dt.date.today())

    def lease(self, since, t=None, hold=3600, timed=True):
        p = run_job.lease_path("apply")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"holder": "F", "t": time.time() if t is None else t, "since": since, "hold": hold,
                                 "timed": timed}), encoding="utf-8")

    def test_a_run_whose_timed_lease_is_live_reads_running_until_its_end_is_on_record(self):
        day = self.handed()
        with mock.patch.dict(os.environ, {run_job.TIMED: "1"}):
            self.assertEqual(run_job.take_lease("apply", "F"), (True, ""))
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, running")
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(run_job.TIMED, None)
            self.assertEqual(run_job.take_lease("apply", "F"), (True, ""))  # the same run takes it again, as a claim does
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, running")
        run_job.mark_end("pickup")
        self.assertRegex(run_job.last_run("pickup"), rf"^{day} \d\d:\d\d, done$")
        run_job.give_lease("apply", "F")
        self.assertRegex(run_job.last_run("pickup"), rf"^{day} \d\d:\d\d, done$")

    def test_the_apply_steps_in_their_timer_form_take_a_timed_lease(self):
        """control_page.py marks and apply with --timer run with no JOB_TIMED, so they say it to take_lease."""
        day = self.handed()
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(run_job.TIMED, None)
            self.assertEqual(run_job.take_lease("apply", "F0", timed=True), (True, ""))
        self.assertTrue(json.loads(run_job.lease_path("apply").read_text(encoding="utf-8"))["timed"])
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, running")

    def test_a_chats_lease_an_earlier_days_lease_and_a_dead_runs_lease_are_no_run_that_runs(self):
        day = self.handed()
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(run_job.TIMED, None)
            self.assertEqual(run_job.take_lease("apply", "chat"), (True, ""))
        self.assertNotIn("timed", json.loads(run_job.lease_path("apply").read_text(encoding="utf-8")))
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, started, with no end on record")
        yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        self.lease(f"{yesterday} 23:59:00")
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, started, with no end on record")
        self.lease(f"{dt.date.today().isoformat()} 00:00:30", t=time.time() - 120, hold=60)  # it ran out
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, started, with no end on record")
        self.lease(f"{dt.date.today().isoformat()} 00:00:30", timed=False)
        self.assertEqual(run_job.last_run("pickup"), f"{day} 00:00, started, with no end on record")

    def test_a_publish_owed_is_kept_until_it_is_paid(self):
        """F2 of T27 session 5: the Apply steps in their timer form leave their publish to the end of the Pickup steps,
        and say so here, so check F --timer goes on to the build even when no press waits."""
        self.assertEqual(run_job.publish_owed(), "")
        run_job.owe_publish()
        self.assertRegex(run_job.publish_owed(), rf"^{dt.date.today().isoformat()} \d\d:\d\d:\d\d$")
        self.assertTrue(run_job.publish_paid())
        self.assertEqual(run_job.publish_owed(), "")
        self.assertFalse(run_job.publish_paid())
        p = self.logs / "pickup" / "publish.json"
        p.write_text("not json", encoding="utf-8")
        self.assertEqual(run_job.publish_owed(), "a publish is owed, its record does not read")


RideCase._real_state = staticmethod(run_job._tracker_state)


if __name__ == "__main__":
    unittest.main()
