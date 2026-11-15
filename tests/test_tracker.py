"""Tests for scripts/tracker.py.

Every test works on a copy, in a temp folder, of the workbook tests/rows.py names: the real one, or the one
TEST_TRACKER_FROM names. Subprocess calls get TRACKER_XLSX pointed at that copy, so the real tracker is never
written. A test asks tests/rows.py for the rows it needs, so it passes on any tracker. The last test checks that
the real one and the copied one are byte-identical to how they started.

The follow-up and no-response days are switches he can change on the Settings tab. So each test also gets a copy of
the controls file from tests/rows.py, with the days these tests count written on it, and subprocess calls get
JOB_CONTROLS pointed at that copy.

No test leans on his name or his presets either, so the module passes in his folder and in a starter kit. A test that
names the owner takes a made-up one, the scan of old CV files reads its owner from a me.toml of its own, and the preset
a test names is one the folder's own config/me.toml holds.
"""

import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "tracker.py"
REAL_XLSX = ROOT / "job_search_tracker.xlsx"
NEW_COLS = ["apply_url", "ats", "submitted_by", "confirmation", "panel_scores", "send_mode", "rounds"]
# The column lists as they stood before 4 Nov. New columns only ever go after them.
PIPELINE_BEFORE = ["id", "date_added", "company", "role", "sector", "lane", "geo", "cv_preset", "found_via", "posting_url",
                   "company_url", "posted_date", "deadline", "fit_rating", "verdict", "gap_named", "status", "channel",
                   "contact_person", "cv_file", "cover_letter_file", "build_slug", "sent_date", "follow_up_due",
                   "days_since_sent", "last_update", "next_action", "notes", "outreach_file", "apply_url", "ats",
                   "submitted_by", "confirmation", "panel_scores"]
RADAR_BEFORE = ["radar_id", "date_found", "fit", "lane", "company", "role", "location", "cv_preset", "posted_date", "deadline",
                "posting_url", "found_via", "why_it_fits", "flags", "decision", "pipeline_id", "recruiter_search", "team_search"]
# A made-up owner, never his. A test that names the owner takes this one, and a test of the owner's name reads it from a
# me.toml of its own, so the test reads the same in his folder and in a starter kit.
OWNER = "Ada Lovelace"
HIS = "the candidate"  # his own name, for the test that his files still read as his. A kit's export swaps it for another


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


ORIGINAL_SHA = sha(REAL_XLSX)

sys.path.insert(0, str(ROOT / "scripts"))
import tracker  # noqa: E402  (pure helpers only, no file is touched at import)
from tests import rows as test_rows  # noqa: E402

SOURCE_SHA = sha(test_rows.source())


def noted(row, line):
    """The notes of row with one line added, as with_note writes them."""
    return " | ".join(x for x in (str(row.get("notes") or "").strip(), line) if x)


def last_todo(row, now):
    """What a write that ends row adds after its own line: the to-do row held, dated by the write's day, which now,
    the row after the write, holds as its last_update. Nothing when it held none or a line that waits on them."""
    old = tracker.one_line(row.get("next_action"))
    if not old or tracker.THEIR_MOVE.match(old):
        return ""
    return f" | {str(now['last_update'])[:10]} Its last to-do: {old}"


class TrackerCase(unittest.TestCase):
    SWITCHES = {"replies.follow_up_days": 7, "replies.no_response_days": 30}  # what the tests count on, on the copy

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.xlsx = test_rows.copy_to(self.dir / "tracker.xlsx")
        self.controls = test_rows.controls_to(self.dir / "controls.toml", self.SWITCHES)
        self.env = dict(os.environ, TRACKER_XLSX=str(self.xlsx), JOB_CONTROLS=str(self.controls))

    def tearDown(self):
        self.tmp.cleanup()

    def run_t(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env,
                           capture_output=True, text=True, timeout=120)
        if ok and r.returncode != 0:
            self.fail(f"tracker {args} exited {r.returncode}\nstdout: {r.stdout}\nstderr: {r.stderr}")
        return r

    def migrate(self):
        self.run_t("migrate")

    def wb(self):
        return load_workbook(self.xlsx)

    def records(self, sheet):
        return tracker.rows(self.wb()[sheet])

    def record(self, rid):
        wb = self.wb()
        for name in ("Pipeline", "Archive"):
            for d in tracker.rows(wb[name]):
                if str(d.get("id")) == str(rid):
                    return name, d
        return None, None

    def add(self, **kv):
        r = self.run_t("add", *[f"{k}={v}" for k, v in kv.items()])
        # "added Pipeline id 612: Company | Role"
        return int(r.stdout.split("added Pipeline id ")[1].split(":")[0])

    def leftovers(self):
        return sorted(p.name for p in self.dir.iterdir()
                      if p.name not in ("tracker.xlsx", "tracker.xlsx.lock", "controls.toml"))

    def one_day(self, act):
        """(today, act(today)). A test whose rows are dated from today runs again on a new copy when the day turned
        while it ran, since a sweep or a due after midnight reads those rows a day older than they were written."""
        for _ in range(2):
            today = dt.date.today()
            got = act(today)
            if dt.date.today() == today:
                return today, got
            test_rows.copy_to(self.xlsx)
        self.fail("The day turned twice while the test ran, so run it again.")

    def cut_from(self, first):
        """Give this copy an older shape: on each sheet named in first, drop the column first names and every
        column after it. The real tracker gains columns over time, so a test of the old shape makes it here."""
        wb = self.wb()
        for name, col in first.items():
            ws = wb[name]
            head = tracker.cols_for(ws)
            if col in head:
                ws.delete_cols(head.index(col) + 1, len(head) - head.index(col))
        wb.save(self.xlsx)


class MigrateTests(TrackerCase):
    def setUp(self):
        # The real workbook was migrated on 2026-10-27, 2026-10-29 and 2026-11-04. Drop every column from
        # apply_url to the end of Pipeline and Archive, and from send_mode to the end of Radar, so migrate
        # sees the old shape again. A row is there before the cut, so an update meets the old shape and not a missing id.
        super().setUp()
        self.row = test_rows.at(self.xlsx)[0]
        self.cut_from({"Pipeline": "apply_url", "Archive": "apply_url", "Radar": "send_mode"})

    def test_migrate_twice(self):
        r = self.run_t("migrate")
        self.assertIn("Pipeline: added apply_url, ats, submitted_by, confirmation, panel_scores, send_mode, rounds", r.stdout)
        self.assertIn("Archive: added apply_url, ats, submitted_by, confirmation, panel_scores, send_mode, rounds", r.stdout)
        self.assertIn("Radar: added send_mode, rounds", r.stdout)
        self.assertEqual(tracker.cols_for(self.wb()["Radar"]), tracker.RADAR_COLS)
        wb = self.wb()
        for name in ("Pipeline", "Archive"):
            head = tracker.cols_for(wb[name])
            self.assertEqual(head, tracker.PIPELINE_COLS)
            self.assertEqual(head[-len(NEW_COLS):], NEW_COLS)
        width = wb["Pipeline"].column_dimensions["AD"].width  # apply_url, column 30
        self.assertEqual(width, 30)
        before = sha(self.xlsx)
        r2 = self.run_t("migrate")
        self.assertEqual(r2.stdout.strip(), "nothing to add")
        self.assertEqual(sha(self.xlsx), before)

    def test_new_column_refused_before_migrate(self):
        before = sha(self.xlsx)
        r = self.run_t("update", str(self.row["id"]), "apply_url=https://example.com/job/1", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("run: python3 scripts/tracker.py migrate", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        r = self.run_t("add", "company=Premigrate Co", "role=Role", "ats=ashby", ok=False)
        self.assertIn("run: python3 scripts/tracker.py migrate", r.stderr)
        r = self.run_t("queue", ok=False)
        self.assertIn("run: python3 scripts/tracker.py migrate", r.stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])


class RoundTripTests(TrackerCase):
    def test_add_update_archive_promote(self):
        self.migrate()
        url = "https://jobs.ashbyhq.com/roundtrip/abc-123"
        rid = self.add(company="Roundtrip Co", role="Test Role", status="BUILT", lane="Lane 2",
                       apply_url=url, ats="ashby", found_via="unit test batch")
        sheet, d = self.record(rid)
        self.assertEqual(sheet, "Pipeline")
        self.assertEqual(d["apply_url"], url)
        self.assertEqual(d["ats"], "ashby")

        self.run_t("update", str(rid), "notes=first note", "submitted_by=claude", "confirmation=Thanks page")
        sheet, d = self.record(rid)
        self.assertEqual((d["notes"], d["submitted_by"], d["confirmation"]),
                         ("first note", "claude", "Thanks page"))

        r = self.run_t("archive", str(rid))
        self.assertIn(f"archived id {rid}", r.stdout)
        sheet, d = self.record(rid)
        self.assertEqual(sheet, "Archive")
        for k, v in (("apply_url", url), ("ats", "ashby"), ("submitted_by", "claude"),
                     ("confirmation", "Thanks page"), ("notes", "first note")):
            self.assertEqual(d[k], v)

        r = self.run_t("radar-add", "company=Radar Roundtrip", "role=Radar Role",
                       "posting_url=https://jobs.lever.co/radarco/xyz", "fit=High")
        radar_id = r.stdout.split()[1].rstrip(":")
        r = self.run_t("promote", radar_id)
        new_id = int(r.stdout.strip().split()[-1])
        sheet, d = self.record(new_id)
        self.assertEqual(sheet, "Pipeline")
        self.assertEqual(d["company"], "Radar Roundtrip")
        self.assertEqual(d["status"], "SCOUTED")
        radar = next(x for x in self.records("Radar") if x["radar_id"] == radar_id)
        self.assertEqual(int(radar["pipeline_id"]), new_id)
        self.assertGreater(new_id, rid)
        self.assertEqual(self.leftovers(), [])

    def test_update_keeps_formatting(self):
        self.migrate()
        self.run_t("update", str(test_rows.at(self.xlsx)[0]["id"]), "next_action=keep the styles")
        ws = self.wb()["Pipeline"]
        cols = tracker.cols_for(ws)
        self.assertGreater(len(ws.data_validations.dataValidation), 0)
        self.assertEqual(ws.cell(row=1, column=cols.index("ats") + 1).font.bold, True)
        self.assertEqual(ws.column_dimensions["AD"].width, 30)


class ShowTests(TrackerCase):
    def test_show_pipeline_id(self):
        first = test_rows.at(self.xlsx)[0]
        r = self.run_t("show", str(first["id"]))
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], "[Pipeline]")
        self.assertIn(f"id: {first['id']}", lines)
        self.assertIn(f"company: {first['company']}", lines)
        self.assertTrue(all(": " in ln for ln in lines[1:]))
        self.assertFalse(any(ln.split(": ", 1)[1].startswith("=") for ln in lines[1:]))

    def test_show_prints_the_company_and_the_role_of_a_row(self):
        """It read his row 584 and skipped where that row was gone, as on the kit's empty tracker (12 Nov review of
        T27 session 1). The row is made now."""
        d = test_rows.made(self.xlsx)[0]
        r = self.run_t("show", str(d["id"]))
        self.assertIn(f"company: {d['company']}", r.stdout)
        self.assertIn(f"role: {d['role']}", r.stdout)

    def test_show_radar_id(self):
        first = test_rows.radar(self.xlsx, state=None)[0]
        r = self.run_t("show", str(first["radar_id"]).lower())
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], "[Radar]")
        self.assertIn(f"radar_id: {first['radar_id']}", lines)

    def test_show_missing_exits_1(self):
        r = self.run_t("show", "99999999", ok=False)
        self.assertEqual(r.returncode, 1)
        r = self.run_t("show", "R99999999", ok=False)
        self.assertEqual(r.returncode, 1)


class QueueAndYoursTests(TrackerCase):
    def test_queue(self):
        self.migrate()
        long_next = "Submit through the form " + "x" * 200
        a = self.add(company="Queue A", role="PM", status="BUILT", found_via="QBatch 1",
                     apply_url="https://jobs.ashbyhq.com/qa/1", ats="ashby", next_action=long_next)
        b = self.add(company="Queue B", role="PM", status="BUILT", found_via="QBatch 1")
        c = self.add(company="Queue C", role="PM", status="SCOUTED", found_via="QBatch 1",
                     apply_url="https://jobs.lever.co/qc/1")
        d = self.add(company="Queue D", role="PM", status="BUILT", found_via="Other batch",
                     apply_url="https://jobs.lever.co/qd/1", ats="lever")
        out = self.run_t("queue").stdout.splitlines()
        ids = [ln.split(" | ")[0] for ln in out]
        self.assertIn(str(a), ids)
        self.assertIn(str(d), ids)
        self.assertNotIn(str(b), ids)
        self.assertNotIn(str(c), ids)
        line = next(ln for ln in out if ln.startswith(f"{a} | "))
        parts = line.split(" | ")
        self.assertEqual(parts[:5], [str(a), "Queue A", "PM", "ashby", "https://jobs.ashbyhq.com/qa/1"])
        self.assertLessEqual(len(parts[5]), 80)
        self.assertTrue(parts[5].endswith("..."))
        filtered = [ln.split(" | ")[0] for ln in self.run_t("queue", "qbatch").stdout.splitlines()]
        self.assertEqual(filtered, [str(a)])
        # a parked row (next_action YOURS:) stays out, and the BUILT row with no apply_url is named
        e = self.add(company="Queue E", role="PM", status="BUILT", found_via="QBatch 1",
                     apply_url="https://acme.wd3.myworkdayjobs.com/x/job/1", ats="workday",
                     next_action="YOURS: sign in to Workday https://acme.wd3.myworkdayjobs.com/x/job/1")
        res = self.run_t("queue", "qbatch")
        self.assertNotIn(str(e), [ln.split(" | ")[0] for ln in res.stdout.splitlines()])
        self.assertIn("1 parked rows left out", res.stderr)
        self.assertIn(f"have no apply_url or wait on his answer about built roles: {b}", res.stderr)

    def test_yours(self):
        self.migrate()
        a = self.add(company="Yours A", role="PM", ats="workday",
                     apply_url="https://acme.wd3.myworkdayjobs.com/x", next_action="YOURS: sign in")
        b = self.add(company="Yours B", role="PM", apply_url="https://www.boards.example.com/job/2",
                     next_action="yours: upload the CV")
        c = self.add(company="Yours C", role="PM", posting_url="https://careers.example.org/3",
                     next_action="YOURS: attest")
        self.add(company="Not Yours", role="PM", next_action="Follow up later")
        self.run_t("archive", str(c))
        out = self.run_t("yours").stdout
        # The real workbook has parked rows of its own, so check where the fixture
        # rows land and that every group header counts its own lines.
        groups, counts, tenant = {}, {}, None
        for ln in out.splitlines():
            if ln.startswith("  "):
                groups[tenant].append(ln)
            else:
                tenant, n = ln.rsplit(" (", 1)
                groups[tenant], counts[tenant] = [], int(n.rstrip(")"))
        self.assertEqual(counts, {t: len(m) for t, m in groups.items()})
        self.assertIn(f"  {a} | Yours A | PM | YOURS: sign in", groups["workday"])
        self.assertEqual(groups["boards.example.com"], [f"  {b} | Yours B | PM | yours: upload the CV"])
        self.assertEqual(groups["careers.example.org"], [f"  {c} | Yours C | PM | YOURS: attest"])
        self.assertNotIn("Not Yours", out)


class CountTests(TrackerCase):
    def test_count(self):
        self.migrate()
        self.add(company="Count A", role="PM", found_via="CountTest", status="INTERVIEW",
                 sent_date="2031-01-15")
        self.add(company="Count B", role="PM", found_via="CountTest", status="REJECTED",
                 sent_date="2031-01-20")
        self.add(company="Count C", role="PM", found_via="CountTest", status="SENT",
                 sent_date="2031-01-21", notes="sent_date approximate (set by tracker.py on 2031-01-21)")
        nodate = self.add(company="Count D", role="PM", found_via="CountTest", status="BUILT")
        wb = self.wb()
        recs = tracker.rows(wb["Pipeline"]) + tracker.rows(wb["Archive"])
        want_no_date = sum(1 for d in recs if str(d.get("status")).upper() == "SENT" and not d.get("sent_date"))
        want_approx = sum(1 for d in recs if d.get("sent_date")
                          and "sent_date approximate" in str(d.get("notes") or ""))
        want_sends = sum(1 for d in recs if d.get("sent_date"))
        out = self.run_t("count").stdout
        lines = out.splitlines()
        self.assertEqual(lines[0].split(), ["month", "sends", "positive", "rejected"])
        self.assertIn(["2031-01", "3", "1", "1"], [ln.split() for ln in lines])
        self.assertIn(["CountTest", "3", "1", "1"], [ln.split() for ln in lines])
        totals = [ln.split() for ln in lines if ln.startswith("total")]
        self.assertEqual(int(totals[0][1]), want_sends)
        self.assertEqual(totals[0], totals[1])
        self.assertIn(f"SENT rows with no sent_date: {want_no_date}", out)
        self.assertIn(f"Counted sends marked sent_date approximate: {want_approx}", out)
        self.assertEqual(lines[-1], "Replies count only what was pasted into the tracker.")
        self.assertGreaterEqual(want_approx, 1)
        self.assertTrue(nodate)


class OutcomesTests(unittest.TestCase):
    """The read of what got replies, on a small workbook made here, so the counts can be checked by hand."""

    RECORDS = {"Pipeline": [
        dict(lane="Lane 1", cv_preset="EU", channel="LinkedIn", status="SENT", sent_date="2031-01-01",
             apply_url="https://job-boards.greenhouse.io/acme/jobs/1", posting_url="https://acme.wd3.myworkdayjobs.com/x"),
        dict(lane="1", cv_preset="EU", status="REJECTED", sent_date="2031-01-02", posting_url="https://acme.wd3.myworkdayjobs.com/x"),
        dict(lane=1, status="INTERVIEW", posting_url="https://www.linkedin.com/jobs/view/123"),  # positive with no send
        dict(lane="Lane 3", cv_preset="MY", channel="Portal", status="BUILT", apply_url="https://jobs.lever.co/a/1"),  # not counted
        dict(lane="Lane X", cv_preset="MY", channel="Portal", status="SCOUTED"),  # not counted
    ], "Archive": [
        dict(company="Twice", lane="lane 2", cv_preset="GULF", channel="Email", status="REPLIED", sent_date="2031-01-03",
             apply_url="https://twice.example/careers/1"),
        dict(company="Twice", lane="Lane 2", cv_preset="GULF", channel="Email", status="NO RESPONSE", sent_date="2031-01-04",
             apply_url="not a url at all"),
        dict(lane="Lane 2b", cv_preset="Egypt", channel="Email", status="OFFER DECLINED", sent_date="2031-01-05"),
        dict(cv_preset="GULF", status=" rejected ", apply_url="mailto:jobs@acme.example"),  # rejected with no send
    ]}

    def book(self, records=None):
        wb = Workbook()
        for name, rows in (records or self.RECORDS).items():
            ws = wb.create_sheet(name)
            ws.append(tracker.PIPELINE_COLS)
            for i, r in enumerate(rows):
                ws.append([dict(r, id=i + 1, company=r.get("company", "Co")).get(c) for c in tracker.PIPELINE_COLS])
        return wb

    def table(self, title, data=None):
        data = data or tracker.outcome_tables(self.book())
        return next(t["rows"] for t in data["tables"] if t["title"] == title)

    def test_the_four_tables_by_hand(self):
        data = tracker.outcome_tables(self.book())
        self.assertEqual([t["title"] for t in data["tables"]], ["Lane", "CV preset", "ATS tier", "Route"])
        self.assertEqual(data["total"], [5, 3, 2])
        self.assertEqual(self.table("Lane"), [["Lane 1", 2, 1, 1], ["Lane 2", 2, 1, 0], ["Lane 2b", 1, 1, 0], ["not recorded", 0, 0, 1]])
        self.assertEqual(self.table("CV preset"), [["Egypt", 1, 1, 0], ["EU", 2, 0, 1], ["GULF", 2, 1, 1], ["not recorded", 0, 1, 0]])
        self.assertEqual(self.table("Route"), [["Email", 3, 2, 0], ["LinkedIn", 1, 0, 0], ["not recorded", 1, 1, 2]])
        self.assertEqual(self.table("ATS tier"), [["green", 1, 0, 0], ["amber", 0, 0, 0], ["red", 1, 0, 1], ["unknown", 1, 2, 0], ["no link", 2, 1, 1]])

    def test_every_table_adds_up_to_the_total(self):
        data = tracker.outcome_tables(self.book())
        for t in data["tables"]:
            with self.subTest(table=t["title"]):
                self.assertEqual([sum(r[i] for r in t["rows"]) for i in (1, 2, 3)], data["total"])

    def test_only_the_obvious_lane_spelling_is_merged(self):
        for raw, want in (("1", "Lane 1"), (1, "Lane 1"), (1.0, "Lane 1"), ("Lane 1", "Lane 1"), ("lane 2", "Lane 2"),
                          ("LANE3", "Lane 3"), (" Lane  1 ", "Lane 1"), ("Lane 2b", "Lane 2b"), ("Ops", "Ops"), (None, "")):
            with self.subTest(raw=raw):
                self.assertEqual(tracker.lane_name(raw), want)

    def test_the_tier_reads_the_apply_link_first_and_never_the_network(self):
        import ats
        with mock.patch.object(ats, "http_fetch", side_effect=AssertionError("network")), \
             mock.patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            self.assertEqual(self.table("ATS tier")[0], ["green", 1, 0, 0])
            self.assertEqual(tracker.tier_of({"apply_url": "https://jobs.ashbyhq.com/a/1", "posting_url": "https://x.icims.com/1"}), "green")
            self.assertEqual(tracker.tier_of({"apply_url": "", "posting_url": "https://x.icims.com/1"}), "red")
            self.assertEqual(tracker.tier_of({"apply_url": "www.linkedin.com/jobs/view/1"}), "amber")
            self.assertEqual(tracker.tier_of({"apply_url": "https://acme.example/jobs/1"}), "unknown")
            self.assertEqual(tracker.tier_of({"apply_url": "https://[::1/job"}), "no link")
            self.assertEqual(tracker.tier_of({"apply_url": "  ", "posting_url": None}), "no link")

    def test_words_and_mail_addresses_in_a_link_cell_are_no_link(self):
        for cell in ("not a url at all", "LinkedIn post, Jane Doe", "Pasted JD, no link", "LinkedIn posting", "LinkedIn listing",
                     "LinkedIn: Acme Product Manager, Acme Go, Lisbon", "LinkedIn post, jane.doe@acme.example",
                     "Posting (apply: sam.lee@globex.example)", "LinkedIn listing (older copy: jobs.example.cz/offer/28926)",
                     "cv@initech.example", "careers@globex.example (email application)", "mailto:careers@initech.example",
                     "ftp://acme.example/1"):
            with self.subTest(cell=cell):
                self.assertEqual(tracker.tier_of({"posting_url": cell}), "no link")

    def test_a_real_address_still_classifies_with_a_note_after_it_or_no_scheme(self):
        for cell, want in (("https://acme.wd3.myworkdayjobs.com/AcmeCareers (JR100001)", "red"),
                           ("https://www.globex.example/careers/ (LinkedIn posting pasted 2031-01-10)", "unknown"),
                           ("https://initech.example (post pasted 2031-01-21, apply by email careers@initech.example)", "unknown"),
                           ("acme.example/careers", "unknown"), ("globex-networks.hire.trakstar.com", "unknown")):
            with self.subTest(cell=cell):
                self.assertEqual(tracker.tier_of({"posting_url": cell}), want)

    def test_words_in_the_apply_cell_leave_the_posting_link_to_decide(self):
        self.assertEqual(tracker.tier_of({"apply_url": "by email", "posting_url": "https://x.icims.com/1"}), "red")

    def test_the_ats_column_comes_before_the_link(self):
        for ats_name, want in (("workday", "red"), ("Workday", "red"), ("Greenhouse", "green"), ("phenom", "amber")):
            with self.subTest(ats=ats_name):
                self.assertEqual(tracker.tier_of({"ats": ats_name, "apply_url": "https://careers.acme.example/jobs/1"}), want)
        self.assertEqual(tracker.tier_of({"ats": "workday"}), "red")
        self.assertEqual(tracker.tier_of({"ats": "Company page form", "apply_url": "https://careers.acme.example/jobs/1"}), "unknown")
        self.assertEqual(tracker.tier_of({"ats": "Company page form", "apply_url": "https://jobs.lever.co/a/1"}), "green")
        self.assertEqual(tracker.tier_of({"ats": "Company page form"}), "no link")

    def test_an_ats_named_in_the_channel_comes_before_the_link(self):
        by_ashby = {"channel": "Company site (Ashby)", "posting_url": "https://www.linkedin.com/jobs/view/1"}
        by_greenhouse = {"channel": "Company site (Greenhouse), submitted by hand", "apply_url": "https://careers.acme.example/jobs/1"}
        for row, want in ((by_ashby, "green"), (by_greenhouse, "green"), ({"channel": "Company site (Ashby)"}, "green"),
                          ({"channel": "Company site (Workday)", "apply_url": "https://jobs.lever.co/a/1"}, "red"),
                          ({"ats": "workday", "channel": "Company site (Ashby)"}, "red")):
            with self.subTest(row=row):
                self.assertEqual(tracker.tier_of(row), want)

    def test_a_channel_word_only_counts_as_a_whole_ats_name(self):
        for channel, want in (("Clever referral", "no link"), ("jobs.ashbyhq.com", "no link"), ("LinkedIn", "no link"),
                              ("LinkedIn, check Easy Apply", "no link"), ("Company site", "no link"), (None, "no link")):
            with self.subTest(channel=channel):
                self.assertEqual(tracker.tier_of({"channel": channel}), want)

    def test_a_linkedin_listing_does_not_decide_the_tier(self):
        import ats
        listing = "https://www.linkedin.com/jobs/view/1"
        for row, want in (({"posting_url": listing}, "unknown"), ({"posting_url": "www.linkedin.com/jobs/view/1"}, "unknown"),
                          ({"channel": "LinkedIn", "posting_url": listing}, "unknown"),
                          ({"ats": ats.LINKEDIN, "posting_url": listing}, "unknown"),
                          ({"apply_url": "by email", "posting_url": listing}, "unknown"),
                          ({"apply_url": listing}, "amber"), ({"ats": ats.LINKEDIN, "apply_url": listing}, "amber"),
                          ({"apply_url": listing, "posting_url": "https://jobs.lever.co/a/1"}, "amber"),
                          ({"posting_url": "https://acme.phenompeople.com/1"}, "amber")):
            with self.subTest(row=row):
                self.assertEqual(tracker.tier_of(row), want)

    def test_every_tier_shows_even_at_zero(self):
        data = tracker.outcome_tables(self.book({"Pipeline": [], "Archive": []}))
        self.assertEqual(self.table("ATS tier", data), [[t, 0, 0, 0] for t in ("green", "amber", "red", "unknown", "no link")])
        self.assertEqual(self.table("Lane", data), [])

    def test_a_route_is_a_plain_name_and_no_address_reaches_the_page(self):
        cells = ["Email someone@example.com", "name@example.com", "LinkedIn DM", "Google Careers portal", "WhatsApp to him", "Recruiter call", ""]
        data = tracker.outcome_tables(self.book({"Pipeline": [dict(channel=c, status="SENT", sent_date="2031-01-01") for c in cells], "Archive": []}))
        self.assertEqual(self.table("Route", data), [["Company site or form", 1, 0, 0], ["Email", 2, 0, 0], ["LinkedIn", 1, 0, 0],
                                                     ["Recruiter", 1, 0, 0], ["WhatsApp", 1, 0, 0], ["not recorded", 1, 0, 0]])
        self.assertNotIn("@", str(data))

    def test_it_says_small_sample_and_rows_and_holds_no_rate(self):
        data = tracker.outcome_tables(self.book())
        for word in ("small", "reached the tracker", "rows"):
            self.assertIn(word, data["note"])
        self.assertNotIn("%", str(data))
        self.assertNotRegex(str(data), r"(?i)\brate\b|\bpercent|\brank")
        self.assertNotRegex(str(data), "\u2014|--|;")

    def test_the_shape_is_json(self):
        data = tracker.outcome_tables(self.book())
        self.assertEqual(json.loads(json.dumps(data)), data)  # sends are ints, not bools


class OutcomesCommandTests(TrackerCase):
    def test_it_prints_four_tables_with_counts_totals_and_writes_nothing(self):
        before = sha(self.xlsx)
        out = self.run_t("outcomes").stdout
        self.assertEqual(sha(self.xlsx), before)
        lines = [ln.split() for ln in out.splitlines()]
        for head in (["Lane"], ["CV", "preset"], ["Route"], ["ATS", "tier"]):
            self.assertIn(head + ["sends", "positive", "rejected"], lines)
        count = [ln.split() for ln in self.run_t("count").stdout.splitlines() if ln.startswith("total")][0]
        totals = [ln for ln in lines if ln and ln[0] == "total"]
        self.assertEqual(len(totals), 4)
        self.assertTrue(all(t == count for t in totals), totals)  # the same definition as count
        self.assertNotIn("%", out)
        self.assertIn(tracker.outcome_tables(self.wb())["note"], out)
        self.assertIn(tracker.COUNT_LEGEND, out)


class ExistsTests(TrackerCase):
    def test_normalise_url(self):
        n = tracker.normalise_url
        for u in ("https://www.linkedin.com/jobs/view/4012345678",
                  "https://www.linkedin.com/jobs/view/4012345678/?refId=abc&trackingId=x",
                  "https://nl.linkedin.com/jobs/view/senior-product-manager-2-at-acme-4012345678",
                  "https://www.linkedin.com/jobs/view/senior-product-manager-at-acme-4012345678/",
                  "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=4012345678",
                  "https://www.linkedin.com/jobs/search/?currentJobId=4012345678&keywords=pm",
                  "linkedin.com/jobs/view/4012345678"):
            self.assertEqual(n(u), "linkedin:4012345678", u)
        self.assertEqual(n("HTTPS://WWW.Example.COM/Jobs/12/?utm_source=x#apply"), "example.com/Jobs/12")
        self.assertEqual(n("http://example.com/Jobs/12"), "example.com/Jobs/12")
        # The whole query is dropped, as the spec says.
        self.assertEqual(n("https://careers.acme.example/job?gh_jid=5000000101&utm_source=li"),
                         "careers.acme.example/job")
        self.assertEqual(n("https://job-boards.greenhouse.io/ghco/jobs/7012345?gh_jid=7012345"),
                         "job-boards.greenhouse.io/ghco/jobs/7012345")
        self.assertEqual(n(""), "")

    def test_a_workday_job_is_host_site_and_job_id(self):
        # The link LinkedIn hands out (/en-US/), the one a board sweep reads, one with no location, another case, /apply.
        n = tracker.normalise_url
        for u in ("https://acme.wd102.myworkdayjobs.com/en-US/AcmeExternalCareerSite/job/Kuala-Lumpur/Team-Lead--Product-Management_JR000478",
                  "https://acme.wd102.myworkdayjobs.com/AcmeExternalCareerSite/job/Kuala-Lumpur/Team-Lead--Product-Management_JR000478",
                  "https://acme.wd102.myworkdayjobs.com/en-US/AcmeExternalCareerSite/job/Team-Lead--Product-Management_JR000478",
                  "https://acme.wd102.myworkdayjobs.com/acmeexternalcareersite/job/Kuala-Lumpur/Team-Lead--Product-Management_JR000478/",
                  "https://acme.wd102.myworkdayjobs.com/AcmeExternalCareerSite/job/Kuala-Lumpur/Team-Lead--Product-Management_JR000478/apply",
                  "https://acme.wd102.myworkdayjobs.com/AcmeExternalCareerSite/job/Kuala-Lumpur/Team-Lead_JR000478/apply/applyManually?s=li",
                  "https://acme.wd102.myworkdayjobs.com/AcmeExternalCareerSite/details/Team-Lead--Product-Management_JR000478"):
            self.assertEqual(n(u), "acme.wd102.myworkdayjobs.com/acmeexternalcareersite/jr000478", u)
        self.assertEqual(n("https://globex.wd1.myworkdayjobs.com/en-US/Global_External_Site/job/Program-Lead_R0000037-1"),
                         "globex.wd1.myworkdayjobs.com/global_external_site/r0000037-1")
        # A Workday link that names no job, and a job path on another host, keep the plain form.
        self.assertEqual(n("https://initech.wd3.myworkdayjobs.com/en-US/InitechCareers/job/Lisbon-Portugal/"),
                         "initech.wd3.myworkdayjobs.com/en-US/InitechCareers/job/Lisbon-Portugal")
        self.assertEqual(n("https://umbrella.wd3.myworkdayjobs.com/JobsatUmbrella"), "umbrella.wd3.myworkdayjobs.com/JobsatUmbrella")
        self.assertEqual(n("https://example.com/en-US/Site/job/Ghent/PM_R1"), "example.com/en-US/Site/job/Ghent/PM_R1")
        s = tracker.same_job
        self.assertTrue(s("https://hooli.wd103.myworkdayjobs.com/en-US/Hooli_External/job/Billund/Product-Manager_0000012390",
                          "https://hooli.wd103.myworkdayjobs.com/Hooli_External/job/Billund/Product-Manager---mobile-apps_0000012390"))
        self.assertFalse(s("https://hooli.wd103.myworkdayjobs.com/Hooli_External/job/Billund/Product-Manager_0000012390",
                           "https://hooli.wd103.myworkdayjobs.com/Hooli_External/job/Billund/Product-Manager_0000012391"))
        self.assertFalse(s("https://umbrella.wd3.myworkdayjobs.com/JobsatUmbrella/job/Ghent/PO_JR100068",
                           "https://umbrella.wd3.myworkdayjobs.com/JobsatUmbrella/job/Ghent/PO_JR100068-1"))

    def test_same_job_query_rules(self):
        # Regression: a URL that gains a job key (?gh_jid=) is still the same job.
        s = tracker.same_job
        self.assertTrue(s("https://job-boards.greenhouse.io/ghco/jobs/7012345?gh_jid=7012345",
                          "https://job-boards.greenhouse.io/ghco/jobs/7012345"))
        self.assertTrue(s("https://jobs.example.com/r/9?jobid=9&token=abc", "jobs.example.com/r/9/"))
        self.assertTrue(s("https://www.acme.example/careers/job/?hr=show-job%2F200045&locale=da_DK",
                          "https://www.acme.example/careers/job/?hr=show-job%2F200045&locale=en_US"))
        self.assertTrue(s("https://example.com/a?utm_source=x", "https://example.com/a?utm_source=y"))
        # A job key with a different value on both sides names a different job.
        self.assertFalse(s("https://www.globex.example/careers/find-a-role/position/?jobid=1",
                           "https://www.globex.example/careers/find-a-role/position/?jobid=2"))
        self.assertFalse(s("https://initech.example/job/?jobid=5550001234", "https://initech.example/job/?JobId=1"))
        self.assertFalse(s("https://www.acme.example/careers/job/?hr=show-job%2F999999",
                           "https://www.acme.example/careers/job/?hr=show-job%2F200045&locale=en_US"))
        self.assertFalse(s("https://example.com/a", "https://example.com/b"))
        self.assertFalse(s("", ""))
        self.assertTrue(s("https://www.linkedin.com/jobs/view/4012345678/?refId=1",
                          "https://www.linkedin.com/jobs/search/?currentJobId=4012345678"))
        self.assertTrue(s("mailto:Jobs@Example.com?subject=A", "mailto:jobs@example.com"))

    def test_exists_url_query_rules(self):
        gh = self.add(company="GH Co", role="PM", posting_url="https://job-boards.greenhouse.io/ghco/jobs/7012345")
        fx = self.add(company="Job Key Co", role="PM", posting_url="https://jobkey.example/job/?jobid=5550001234")
        r = self.run_t("exists", "https://job-boards.greenhouse.io/ghco/jobs/7012345?gh_jid=7012345", ok=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(str(gh), r.stdout.split())
        r = self.run_t("exists", "https://jobkey.example/job/?jobid=5550001234&utm_source=li", ok=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(str(fx), r.stdout.split())
        r = self.run_t("exists", "https://jobkey.example/job/?jobid=1111111111", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")

    def test_exists_by_url(self):
        self.migrate()
        rid = self.add(company="Exists Co", role="PM",
                       posting_url="https://www.linkedin.com/jobs/view/4999999991/",
                       apply_url="https://Jobs.Example.com/Role/77/?utm=1#x")
        forms = ["https://www.linkedin.com/jobs/view/4999999991",
                 "https://www.linkedin.com/jobs/view/product-manager-at-exists-co-4999999991/",
                 "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=4999999991",
                 "https://www.linkedin.com/jobs/search/?currentJobId=4999999991&geoId=1",
                 "https://www.jobs.example.com/Role/77",
                 "jobs.example.com/Role/77/"]
        for u in forms:
            r = self.run_t("exists", u, ok=False)
            self.assertEqual(r.returncode, 0, u)
            self.assertTrue(r.stdout.startswith(f"{rid} Pipeline Exists Co | PM"), r.stdout)
        r = self.run_t("exists", "https://www.linkedin.com/jobs/view/4999999992/", ok=False)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")
        # Radar rows match too.
        radar = test_rows.radar(self.xlsx, state=None)[0]
        self.assertTrue(radar.get("posting_url"), radar["radar_id"])
        r = self.run_t("exists", radar["posting_url"], ok=False)
        self.assertEqual(r.returncode, 0)
        self.assertIn(str(radar["radar_id"]), r.stdout.split())
        # The two-argument form is unchanged.
        first = test_rows.at(self.xlsx)[0]
        self.assertEqual(self.run_t("exists", first["company"], first["role"], ok=False).returncode, 0)
        self.assertEqual(self.run_t("exists", "No Such Company Ltd", "No Role", ok=False).returncode, 1)

    def test_exists_reads_the_other_linkedin_forms_of_a_posting(self):
        """A posting saved as a LinkedIn view link is found by its collections link too. It read his row 584 and
        skipped where that row was gone (12 Nov review of T27 session 1). The row is made now, with a job number no
        posting of his holds."""
        d = test_rows.made(self.xlsx, posting_url="https://www.linkedin.com/jobs/view/9999999901/")[0]
        r = self.run_t("exists", "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=9999999901",
                       ok=False)
        self.assertEqual(r.returncode, 0)
        self.assertIn(str(d["id"]), r.stdout.split())


class UpdateRuleTests(TrackerCase):
    def test_archive_row_moves_back_on_reply(self):
        self.migrate()
        src = test_rows.at(self.xlsx, sheet="Archive")[0]
        rid = src["id"]
        n_pipe, n_arch = len(self.records("Pipeline")), len(self.records("Archive"))
        r = self.run_t("update", str(rid), "status=REPLIED", "next_action=Answer the recruiter")
        self.assertIn(f"moved id {rid} from Archive back to Pipeline", r.stdout)
        sheet, d = self.record(rid)
        self.assertEqual(sheet, "Pipeline")
        self.assertEqual(d["status"], "REPLIED")
        self.assertEqual(d["next_action"], "Answer the recruiter")
        for k, v in src.items():
            if k in ("_row", "status", "next_action", "last_update", "days_since_sent") or v in (None, ""):
                continue
            self.assertEqual(d.get(k), v, k)
        self.assertEqual(len(self.records("Pipeline")), n_pipe + 1)
        self.assertEqual(len(self.records("Archive")), n_arch - 1)
        self.assertTrue(str(d["days_since_sent"] or "").startswith("=IF(") or not d.get("sent_date"))

    def test_archive_row_stays_on_other_status(self):
        src = test_rows.at(self.xlsx, sheet="Archive")[0]
        r = self.run_t("update", str(src["id"]), "status=REJECTED")
        self.assertNotIn("moved", r.stdout)
        self.assertEqual(self.record(src["id"])[0], "Archive")

    def test_sent_without_date_gets_today_marked_approximate(self):
        rid = self.add(company="Sent Today Co", role="PM", status="BUILT", notes="built clean")
        self.run_t("update", str(rid), "status=SENT")
        _, d = self.record(rid)
        today = dt.date.today()
        self.assertEqual(tracker.parse_date(d["sent_date"]), today)
        self.assertEqual(d["notes"], f"built clean | sent_date approximate (set by tracker.py on {today.isoformat()})")
        self.assertEqual(tracker.parse_date(d["follow_up_due"]), today + dt.timedelta(days=self.SWITCHES["replies.follow_up_days"]))

    def test_sent_with_given_date_is_kept(self):
        rid = self.add(company="Sent Given Co", role="PM", status="BUILT")
        self.run_t("update", str(rid), "status=SENT", "sent_date=2026-10-01")
        _, d = self.record(rid)
        self.assertEqual(tracker.parse_date(d["sent_date"]), dt.date(2026, 10, 1))
        self.assertNotIn("approximate", str(d.get("notes") or ""))
        self.assertEqual(tracker.parse_date(d["follow_up_due"]), dt.date(2026, 10, 8))

    def test_no_sent_date_invented_without_status_sent(self):
        rid = self.add(company="No Date Co", role="PM", status="BUILT")
        self.run_t("update", str(rid), "status=REPLIED")
        self.run_t("update", str(rid), "notes=still no date")
        _, d = self.record(rid)
        self.assertIsNone(d.get("sent_date"))
        self.assertIsNone(d.get("follow_up_due"))

    def test_sent_again_keeps_existing_date(self):
        rid = self.add(company="Already Sent Co", role="PM", status="SENT", sent_date="2026-10-02")
        self.run_t("update", str(rid), "status=SENT")
        _, d = self.record(rid)
        self.assertEqual(tracker.parse_date(d["sent_date"]), dt.date(2026, 10, 2))
        self.assertNotIn("approximate", str(d.get("notes") or ""))

    def test_enum_warning(self):
        rid = self.add(company="Enum Co", role="PM")
        r = self.run_t("update", str(rid), "lane=Lane 9", "verdict=meh", "cv_preset=XX", "fit_rating=abc")
        self.assertEqual(r.returncode, 0)
        warn = [ln for ln in r.stderr.splitlines() if ln.startswith("warning:")]
        self.assertEqual(len(warn), 3, r.stderr)
        for k in ("lane=Lane 9", "verdict=meh", "cv_preset=XX"):
            self.assertTrue(any(k in ln for ln in warn), k)
        self.assertFalse(any("fit_rating" in ln for ln in warn))
        _, d = self.record(rid)
        self.assertEqual((d["lane"], d["verdict"], d["cv_preset"]), ("Lane 9", "meh", "XX"))
        # A preset this folder's config/me.toml names, read as the command reads it: the first of his in his folder,
        # HOME in a kit. A file that names none gives HOME and REMOTE, so there is always one.
        r = self.run_t("update", str(rid), "lane=Lane 1", "verdict=clean", f"cv_preset={tracker.PRESETS[0]}")
        self.assertEqual(r.stderr, "")
        # Regression: an unknown status warns and is written too, never refused (spec 11b).
        r = self.run_t("update", str(rid), "status=applied", ok=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr.strip().splitlines(),
                         [f"warning: status=APPLIED is not in the list ({', '.join(tracker.STATUSES)}). Written anyway."])
        self.assertEqual(self.record(rid)[1]["status"], "APPLIED")
        r = self.run_t("update", str(rid), "status=BUILT")
        self.assertEqual(r.stderr, "")
        self.assertEqual(self.record(rid)[1]["status"], "BUILT")


class LockAndSaveTests(TrackerCase):
    def test_parallel_updates_all_land(self):
        self.migrate()
        ids = [d["id"] for d in test_rows.at(self.xlsx, n=4)]
        procs = [subprocess.Popen([sys.executable, str(SCRIPT), "update", str(i),
                                   f"confirmation=parallel {i}", f"next_action=parallel note {i}"],
                                  env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for i in ids]
        results = [p.communicate(timeout=120) + (p.returncode,) for p in procs]
        for out, err, rc in results:
            self.assertEqual(rc, 0, err)
        for i in ids:
            _, d = self.record(i)
            self.assertEqual(d["confirmation"], f"parallel {i}")
            self.assertEqual(d["next_action"], f"parallel note {i}")
        self.assertEqual(self.leftovers(), [])

    def test_failed_save_leaves_no_temp_file(self):
        class Boom:
            def save(self, path):
                Path(path).write_bytes(b"half a workbook")
                raise OSError("disk full")

        before = sha(self.xlsx)
        lock = self.xlsx.with_name(self.xlsx.name + ".lock")
        with mock.patch.object(tracker, "XLSX", self.xlsx), mock.patch.object(tracker, "LOCK", lock):
            tracker.load(write=True)
            with self.assertRaises(OSError):
                tracker.save(Boom())
            self.assertIsNone(tracker._lock_fd)
            # The lock is free again: a second write load does not block.
            tracker.load(write=True)
            tracker.unlock()
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])

    def test_save_is_atomic_and_keeps_mode(self):
        mode = os.stat(self.xlsx).st_mode & 0o777
        self.run_t("format")
        self.assertEqual(os.stat(self.xlsx).st_mode & 0o777, mode)
        self.assertEqual(self.leftovers(), [])
        load_workbook(self.xlsx)


class ZzOriginalTests(unittest.TestCase):
    def test_zz_real_workbook_unchanged(self):
        self.assertEqual(sha(REAL_XLSX), ORIGINAL_SHA)
        self.assertEqual(sha(test_rows.source()), SOURCE_SHA)  # the workbook the tests copied, when TEST_TRACKER_FROM names one


class RadarDecideTests(TrackerCase):
    def open_row(self):
        return test_rows.radar(self.xlsx)[0]

    def test_radar_decide_writes_pass_and_only_there(self):
        rid = self.open_row()["radar_id"]
        before = [d["radar_id"] for d in tracker.rows(self.wb()["Radar"]) if d.get("decision") == "Pass"]
        r = self.run_t("radar-decide", rid, "decision=pass")
        self.assertIn(f"{rid} passed", r.stdout)
        wb = self.wb()
        row = next(d for d in tracker.rows(wb["Radar"]) if d["radar_id"] == rid)
        self.assertEqual((row["decision"], row["pipeline_id"]), ("Pass", None))
        self.assertEqual([d["radar_id"] for d in tracker.rows(wb["Radar"]) if d.get("decision") == "Pass"], sorted(before + [rid], key=lambda x: int(x[1:])))

    def test_radar_decide_refuses_what_it_cannot_hold(self):
        decided = test_rows.radar(self.xlsx, state="passed")[0]["radar_id"]
        promoted = test_rows.radar(self.xlsx, state="promoted")[0]["radar_id"]
        rid = self.open_row()["radar_id"]
        before = sha(self.xlsx)
        for args, why in (((decided, "decision=pass"), "already has the decision"),
                          ((promoted, "decision=pass"), "already promoted"),
                          ((rid, "decision=promote"), "takes decision=pass"),
                          ((rid, "decision=pass", "fit=High"), "takes decision=pass"),
                          ((rid,), "takes decision=pass"),
                          (("715", "decision=pass"), "is not a Radar id"),
                          (("R999999", "decision=pass"), "no Radar row")):
            with self.subTest(args=args):
                r = self.run_t("radar-decide", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(why, r.stderr)
        self.assertEqual(sha(self.xlsx), before)


class RadarVerdictTests(TrackerCase):
    """A judge from the page writes its verdict on the Radar row, and the row stays open."""

    def open_row(self):
        return test_rows.radar(self.xlsx)[0]

    def test_the_verdict_lands_on_fit_and_why_it_fits(self):
        rid = self.open_row()["radar_id"]
        r = self.run_t("radar-verdict", rid, "fit=Low", "verdict=honest stretch. Payments ops, no Dutch needed.")
        self.assertIn(f"{rid} judged Low, honest stretch", r.stdout)
        row = next(d for d in tracker.rows(self.wb()["Radar"]) if d["radar_id"] == rid)
        today = dt.date.today().isoformat()
        self.assertEqual(row["fit"], "Low")
        self.assertEqual(row["why_it_fits"], f"Judged {today}: honest stretch. Payments ops, no Dutch needed.")
        self.assertEqual((row["decision"], row["pipeline_id"]), (None, None))  # still open, for Build or Pass
        self.run_t("radar-verdict", rid, "fit=High", "verdict=clean. Read again.")  # a second judge writes over the first
        row = next(d for d in tracker.rows(self.wb()["Radar"]) if d["radar_id"] == rid)
        self.assertEqual((row["fit"], row["why_it_fits"]), ("High", f"Judged {today}: clean. Read again."))

    def test_radar_verdict_refuses_what_it_cannot_hold(self):
        decided = test_rows.radar(self.xlsx, state="passed")[0]["radar_id"]
        promoted = test_rows.radar(self.xlsx, state="promoted")[0]["radar_id"]
        rid = self.open_row()["radar_id"]
        good = "verdict=clean. Fits."
        before = sha(self.xlsx)
        for args, why in (((decided, "fit=High", good), "already has the decision"),
                          ((promoted, "fit=High", good), "already promoted"),
                          ((rid, "fit=Great", good), "fit is one of"),
                          ((rid, "fit=High", "verdict=great fit"), "verdict starts with"),
                          ((rid, "fit=High", "verdict=clean."), "verdict starts with"),
                          ((rid, "fit=High"), "takes fit= and verdict="),
                          ((rid, "fit=High", good, "decision=Pass"), "takes fit= and verdict="),
                          ((rid,), "takes fit= and verdict="),
                          (("715", "fit=High", good), "is not a Radar id"),
                          (("R999999", "fit=High", good), "no Radar row")):
            with self.subTest(args=args):
                r = self.run_t("radar-verdict", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(why, r.stderr)
        self.assertEqual(sha(self.xlsx), before)


class PageColumnTests(TrackerCase):
    """send_mode and rounds, 4 Nov: the last two columns, and the commands of the page's presses that write them."""

    def first(self, sheet, status):
        """The first row at status on sheet, this copy's own or one tests/rows.py makes."""
        return test_rows.at(self.xlsx, status, 1, sheet)[0]

    def rooms(self, n):
        """n Pipeline rows at Interview. His live tracker may hold none (on 12 Nov his last room closed), so
        tests/rows.py makes the rest at Interview, and no sent row of the copy is moved to make up the count."""
        return test_rows.rooms(self.xlsx, n)

    def open_radar(self):
        return test_rows.radar(self.xlsx)[0]

    def before_4_nov(self):
        """This copy as the tracker stood before 4 Nov, with no send_mode and no rounds on any sheet."""
        self.cut_from({"Pipeline": "send_mode", "Archive": "send_mode", "Radar": "send_mode"})

    def test_the_two_columns_go_last_and_nothing_before_them_moves(self):
        self.assertEqual(tracker.PIPELINE_COLS, PIPELINE_BEFORE + ["send_mode", "rounds"])
        self.assertEqual(tracker.RADAR_COLS, RADAR_BEFORE + ["send_mode", "rounds"])
        self.assertEqual(tracker.SEND_MODES, ("chrome", "chrome-step", "you", "email", "check"))

    def test_an_old_workbook_without_them_still_loads_and_reads(self):
        first = test_rows.at(self.xlsx)[0]  # a row to read, there before the cut
        self.before_4_nov()
        head = tracker.cols_for(self.wb()["Pipeline"])
        self.assertNotIn("send_mode", head)
        _, d = self.record(first["id"])
        self.assertIsNone(d.get("rounds"))
        self.run_t("show", str(first["id"]))
        self.run_t("list")
        self.run_t("queue")
        before = sha(self.xlsx)
        self.run_t("outcomes")
        self.assertEqual(sha(self.xlsx), before)

    def test_a_write_adds_them_at_the_end_of_all_three_headers(self):
        sent = self.first("Pipeline", "SENT")  # there before the cut, as his rows were
        self.before_4_nov()
        self.run_t("outcome", str(sent["id"]), "what=REJECTED")
        wb = self.wb()
        self.assertEqual(tracker.cols_for(wb["Pipeline"])[-2:], ["send_mode", "rounds"])
        self.assertEqual(tracker.cols_for(wb["Archive"])[-2:], ["send_mode", "rounds"])
        self.assertEqual(tracker.cols_for(wb["Radar"]), tracker.RADAR_COLS)
        self.assertEqual(self.run_t("migrate").stdout.strip(), "nothing to add")

    def test_update_and_add_refuse_a_value_off_the_list(self):
        self.migrate()
        i = str(test_rows.at(self.xlsx)[0]["id"])
        before = sha(self.xlsx)
        for args, why in (((i, "send_mode=fax"), "send_mode is one of"),
                          ((i, "rounds=not json"), "rounds is a JSON list"),
                          ((i, 'rounds=[{"at": "4 Nov", "said": "x"}]'), "rounds is a JSON list"),
                          ((i, 'rounds=[{"at": "2026-11-04", "said": "x", "who": "y"}]'), "rounds is a JSON list")):
            with self.subTest(args=args):
                r = self.run_t("update", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(why, r.stderr)
        self.assertIn("send_mode is one of", self.run_t("radar-add", "company=Mode Co", "role=R", "send_mode=fax", ok=False).stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.run_t("update", i, "send_mode=email", 'rounds=[{"at": "2026-11-04", "said": "Screen with Anna"}]')
        _, d = self.record(i)
        self.assertEqual((d["send_mode"], tracker.parse_rounds(d["rounds"])), ("email", [{"at": "2026-11-04", "said": "Screen with Anna"}]))

    def test_outcome_moves_the_stage_with_a_dated_note(self):
        sent = self.first("Pipeline", "SENT")
        r = self.run_t("outcome", str(sent["id"]), "what=REJECTED", "words=They chose someone\nwith more payments years.", "day=2026-11-03")
        self.assertEqual(r.stdout.strip(), f"Moved {tracker.one_line(sent['company'], 80)} to Rejected.")
        _, d = self.record(sent["id"])
        self.assertEqual((d["status"], str(d["last_update"])[:10]), ("REJECTED", dt.date.today().isoformat()))
        # the line, then the to-do the row held, since a role that ends leaves no next step (EndedRoleTests)
        self.assertEqual(d["notes"], noted(sent, "2026-11-03 What happened, Rejected: They chose someone with more payments years.")
                         + last_todo(sent, d))
        self.assertIsNone(d.get("next_action"))
        self.assertIsNone(d.get("rounds"))
        ended = self.first("Pipeline", "SENT")
        self.run_t("outcome", str(ended["id"]), "what=ENDED")
        self.assertEqual(self.record(ended["id"])[1]["status"], "CLOSED")  # ENDED is CLOSED

    def test_next_round_and_an_invite_with_words_become_rounds_as_he_wrote_them(self):
        room = self.rooms(1)[0]
        words = "Round 2 with the CPO\nThu 12 Nov 14:00, a case study."
        r = self.run_t("outcome", str(room["id"]), "what=NEXT", f"words={words}", "day=2026-11-04")
        self.assertEqual(r.stdout.strip(), f"Added the next round to {tracker.one_line(room['company'], 80)}.")
        _, d = self.record(room["id"])
        self.assertEqual(d["status"], "INTERVIEW")
        self.assertEqual(tracker.parse_rounds(d["rounds"])[-1], {"at": "2026-11-04", "said": words, "by": "you"})
        self.assertTrue(d["notes"].endswith("2026-11-04 What happened, Next round."))  # the words went to the round, once
        replied = self.first("Pipeline", "REPLIED")
        r = self.run_t("outcome", str(replied["id"]), "what=INTERVIEW", "words=Screen on Tue with Sam.")
        self.assertEqual(r.stdout.strip(), f"Moved {tracker.one_line(replied['company'], 80)} to Interview.")
        _, d = self.record(replied["id"])
        self.assertEqual([x["said"] for x in tracker.parse_rounds(d["rounds"])], ["Screen on Tue with Sam."])

    def test_answered_keeps_the_status_and_clears_what_waits_on_him(self):
        replied = self.first("Pipeline", "REPLIED")
        r = self.run_t("outcome", str(replied["id"]), "what=ANSWERED", "words=Sent the short form back.")
        self.assertEqual(r.stdout.strip(), f"Noted that you answered {tracker.one_line(replied['company'], 80)}.")
        _, d = self.record(replied["id"])
        self.assertEqual((d["status"], d["next_action"]), ("REPLIED", "None. A reply comes by mail."))
        self.assertIn("What happened, Answered: Sent the short form back.", d["notes"])

    def test_a_reply_on_an_archived_row_brings_it_back(self):
        quiet = self.first("Archive", "NO RESPONSE")
        self.run_t("outcome", str(quiet["id"]), "what=REPLIED", "words=They wrote back after all.")
        sheet, d = self.record(quiet["id"])
        self.assertEqual((sheet, d["status"]), ("Pipeline", "REPLIED"))
        self.assertIn("What happened, Replied: They wrote back after all.", d["notes"])
        if tracker.THEIR_MOVE.match(str(quiet.get("next_action") or "")):
            self.assertIsNone(d.get("next_action"))  # a reply waits on him now

    def test_i_sent_my_answer_on_a_room_keeps_its_next_round(self):
        """Interviews int-1, 4 Nov: on a room, next_action is where the next round lives, so the answer adds the note alone."""
        room = self.rooms(1)[0]
        line = "Team interview with Ana, Thu 12 Nov 10:00 to 10:30 CET, Google Meet."
        self.run_t("update", str(room["id"]), f"next_action={line}")
        r = self.run_t("outcome", str(room["id"]), "what=ANSWERED", "words=Confirmed the slot by mail.")
        self.assertEqual(r.stdout.strip(), f"Noted that you answered {tracker.one_line(room['company'], 80)}.")
        _, d = self.record(room["id"])
        self.assertEqual((d["status"], d["next_action"]), ("INTERVIEW", line))
        self.assertIn("What happened, Answered: Confirmed the slot by mail.", d["notes"])

    def test_their_news_clears_a_line_that_says_it_waits_on_them(self):
        """Applications apps-6 and engine F4, 4 Nov: I sent it writes the line that nothing waits on him, so a reply
        logged after it would read as waiting on them and leave Home. Their news hands the move back."""
        sent = test_rows.at(self.xlsx, "SENT", 3)
        lines = (tracker.ANSWERED_NEXT, "Awaiting response.", "YOURS: send the note to Ana on LinkedIn")
        for d, line in zip(sent, lines):
            self.run_t("update", str(d["id"]), f"next_action={line}")
        self.run_t("outcome", str(sent[0]["id"]), "what=REPLIED", "words=They asked for a call.")
        self.run_t("outcome", str(sent[1]["id"]), "what=INTERVIEW")
        self.run_t("outcome", str(sent[2]["id"]), "what=REPLIED")
        got = [self.record(d["id"])[1] for d in sent]
        self.assertEqual([(d["status"], d.get("next_action")) for d in got],
                         [("REPLIED", None), ("INTERVIEW", None), ("REPLIED", lines[2])])  # a line of his own stays
        import page_model
        self.assertEqual(tracker.THEIR_MOVE.pattern, page_model.THEIR_MOVE.pattern)  # the page reads the row by the same line
        self.assertEqual(tracker.THEIR_MOVE.flags, page_model.THEIR_MOVE.flags)

    def test_an_open_radar_row_he_applied_to_himself_is_promoted(self):
        src = self.open_radar()
        r = self.run_t("outcome", src["radar_id"], "what=INTERVIEW", "words=First call on Monday.")
        self.assertIn("to Interview.", r.stdout)
        radar = next(x for x in self.records("Radar") if x["radar_id"] == src["radar_id"])
        self.assertEqual(radar["decision"], "Promote")
        sheet, d = self.record(radar["pipeline_id"])
        self.assertEqual((sheet, d["status"], d["company"]), ("Pipeline", "INTERVIEW", src["company"]))
        self.assertEqual(tracker.parse_rounds(d["rounds"])[0]["said"], "First call on Monday.")

    def test_next_round_with_no_words_adds_no_empty_round(self):
        room = self.rooms(1)[0]
        r = self.run_t("outcome", str(room["id"]), "what=NEXT", "day=2026-11-04")
        self.assertEqual(r.stdout.strip(), f"Noted a next round on {tracker.one_line(room['company'], 80)}.")
        _, d = self.record(room["id"])
        self.assertEqual((d["status"], [x for x in tracker.parse_rounds(d.get("rounds")) if x["by"] == "you"]), ("INTERVIEW", []))
        self.assertTrue(d["notes"].endswith("2026-11-04 What happened, Next round."))
        sent = self.first("Pipeline", "SENT")
        r = self.run_t("outcome", str(sent["id"]), "what=NEXT")
        self.assertEqual(r.stdout.strip(), f"Moved {tracker.one_line(sent['company'], 80)} to Interview.")
        _, d = self.record(sent["id"])
        self.assertEqual((d["status"], d.get("rounds")), ("INTERVIEW", None))

    def test_outcome_refuses_a_row_in_the_wrong_stage_and_writes_nothing(self):
        rejected, sent, scouted = (self.first("Pipeline", s) for s in ("REJECTED", "SENT", "SCOUTED"))
        name = lambda d: tracker.one_line(d["company"], 80)  # noqa: E731
        rid = self.open_radar()["radar_id"]
        before = sha(self.xlsx)
        for args, why in (((str(rejected["id"]), "what=REJECTED"), f"{name(rejected)} is rejected already, so nothing changed."),
                          ((str(rejected["id"]), "what=OFFER"), f"{name(rejected)} is rejected, so Offer does not fit it and nothing changed."),
                          ((str(sent["id"]), "what=ANSWERED"), f"{name(sent)} is sent and has no reply yet, so there is no reply to answer"),
                          ((str(scouted["id"]), "what=REPLIED"), f"{name(scouted)} is still to decide, so Replied does not fit it"),
                          ((rid, "what=ANSWERED"), "has no reply to answer, so nothing changed."),
                          ((str(sent["id"]), "what=HIRED"), "what is one of"),
                          ((str(sent["id"]), "what=REJECTED", "words=" + "x" * 3001), "words is at most 3000"),
                          ((str(sent["id"]), "what=REJECTED", "status=OFFER"), "outcome takes what, words, day and round"),
                          ((str(sent["id"]), "what=REJECTED", "day=4 Nov"), "day is a date"),
                          (("999999", "what=REJECTED"), "no Pipeline, Archive or Radar row"),
                          (("R999999", "what=REJECTED"), "no Radar row")):
            with self.subTest(args=args):
                r = self.run_t("outcome", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(why, r.stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])

    def test_a_rejected_role_whose_company_comes_back_takes_a_reply_or_an_invite(self):
        """T18, his note of 5 Nov: What happened on a rejected role, for a company that comes back."""
        rejected = test_rows.at(self.xlsx, "REJECTED", 2)
        self.run_t("outcome", str(rejected[0]["id"]), "what=REPLIED", "words=They came back with a new role.")
        self.run_t("outcome", str(rejected[1]["id"]), "what=INTERVIEW", "words=A call on Monday.")
        got = [self.record(d["id"])[1] for d in rejected]
        self.assertEqual([d["status"] for d in got], ["REPLIED", "INTERVIEW"])
        self.assertEqual(tracker.parse_rounds(got[1]["rounds"])[-1]["said"], "A call on Monday.")

    def test_an_ended_role_whose_company_comes_back_takes_a_reply_or_an_invite(self):
        """T27 session 3, 13 Nov: a role he ended with It ended comes back as a rejected one does. When a company called
        off a call and the page had no answer for a cancel, he logged It ended, and then they asked to book the call
        again. The invite with his words is the room's one round, and the old to-do goes into the note. Each row is made
        here and went out: a role closed before it went out takes neither (the test below)."""
        ended = test_rows.made(self.xlsx, 2, "CLOSED")
        for d in ended:
            self.run_t("update", str(d["id"]), "next_action=Team call, Thu 12 Nov 10:00.")
        self.run_t("outcome", str(ended[0]["id"]), "what=REPLIED", "words=They wrote again.", "day=2026-11-13")
        r = self.run_t("outcome", str(ended[1]["id"]), "what=INTERVIEW", "words=Team call again, next week.",
                       "day=2026-11-13")
        self.assertEqual(r.stdout.strip(), f"Moved {tracker.one_line(ended[1]['company'], 80)} to Interview.")
        got = [self.record(d["id"])[1] for d in ended]
        self.assertEqual([d["status"] for d in got], ["REPLIED", "INTERVIEW"])
        self.assertEqual(tracker.parse_rounds(got[1]["rounds"])[-1], {"at": "2026-11-13", "said": "Team call again, next week.", "by": "you"})
        self.assertFalse(got[1].get("next_action"))
        self.assertIn("2026-11-13 What happened, Interview. Its to-do until then: Team call, Thu 12 Nov 10:00.", got[1]["notes"])
        # only a reply or an invite brings it back, and a role he withdrew from stays as he left it
        third = test_rows.at(self.xlsx, "CLOSED", 3)[2]
        withdrawn = test_rows.at(self.xlsx, "WITHDRAWN", 1)[0]
        before = sha(self.xlsx)
        for rid, what in ((third["id"], "NEXT"), (third["id"], "OFFER"), (third["id"], "ANSWERED"), (third["id"], "CANCELLED"),
                          (third["id"], "ENDED"), (withdrawn["id"], "INTERVIEW"), (withdrawn["id"], "REPLIED")):
            with self.subTest(row=rid, what=what):
                r = self.run_t("outcome", str(rid), f"what={what}", "words=x", ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(sha(self.xlsx), before)

    def test_a_role_closed_before_it_went_out_takes_no_reply_and_no_invite(self):
        """T27 session 3, the breaker of 13 Nov: CLOSED is also the status of a role closed before it went out (a triage
        pass, a hold that stood, a deadline that passed), and most CLOSED rows of his tracker have no sent_date. No
        company heard from him on such a role, so it takes neither They replied nor An interview invite, and the
        refusal says so in one line. Without the row, as the page's table per status asks, CLOSED keeps both."""
        never = test_rows.made(self.xlsx, 1, "TO BUILD", notes="2026-09-27 triage: pass.")[0]
        self.run_t("update", str(never["id"]), "status=CLOSED")  # closed before it went out
        _, row = self.record(never["id"])
        self.assertEqual((row["status"], row.get("sent_date")), ("CLOSED", None))
        name = tracker.one_line(never["company"], 80)
        before = sha(self.xlsx)
        for what, label in (("REPLIED", "Replied"), ("INTERVIEW", "Interview")):
            why = f"{name} was closed before it went out, so {label} does not fit it and nothing changed"
            with self.subTest(what=what):
                r = self.run_t("outcome", str(never["id"]), f"what={what}", "words=They wrote.", "day=2026-11-13", ok=False)
                self.assertNotEqual(r.returncode, 0, f"{what} moved a role that never went out: {r.stdout.strip()}")
                self.assertEqual(r.stderr, why + ".\n")
                self.assertEqual(tracker.outcome_problem(never["company"], "CLOSED", what, row=row), why)
                self.assertIsNone(tracker.outcome_problem(never["company"], "CLOSED", what))
        self.assertEqual(sha(self.xlsx), before)
        sent = dict(row, sent_date="2026-10-21")  # the same role had it gone out
        self.assertEqual((tracker.went_out(row), tracker.went_out(sent)), (False, True))
        self.assertIsNone(tracker.outcome_problem(never["company"], "CLOSED", "REPLIED", row=sent))

    def test_a_role_that_comes_back_from_an_end_starts_with_no_old_to_do(self):
        """T27 session 3, the breaker of 13 Nov: a role that ends leaves no old next step, but a row closed before that
        rule kept its line in the cell, as the rows the mail read of 13 Nov closed did. They replied on such a row made
        that line its live next step again, a to-do of the stage before the end. A role that comes back from an end
        starts as a role that comes to a room does: the note keeps its old to-do and next_action is empty. A line that
        says the row waits on them goes with no note."""
        old = "Apply on LinkedIn, then send the note."
        back = [test_rows.made(self.xlsx, 1, s, next_action=old, notes="Made note.")[0] for s in ("REJECTED", "CLOSED")]
        waiting = test_rows.made(self.xlsx, 1, "REJECTED", next_action="Awaiting response.", notes="Made note.")[0]
        self.assertEqual([self.record(d["id"])[1]["next_action"] for d in back], [old, old])  # the cell it kept
        for d in back + [waiting]:
            self.run_t("outcome", str(d["id"]), "what=REPLIED", "words=They came back with a new role.", "day=2026-11-13")
        line = "Made note. | 2026-11-13 What happened, Replied: They came back with a new role."
        for d in back:
            with self.subTest(was=d["status"]):
                _, got = self.record(d["id"])
                self.assertEqual((got["status"], got.get("next_action")), ("REPLIED", None))
                self.assertEqual(got["notes"], f"{line} Its to-do until then: {old}")
        _, got = self.record(waiting["id"])
        self.assertEqual((got["status"], got.get("next_action"), got["notes"]), ("REPLIED", None, line))

    def test_pass_parks_a_role_not_built_yet_and_refuses_any_other(self):
        """T18: Pass in the menu of a role set aside or to build on the Pipeline."""
        scouted = self.first("Pipeline", "SCOUTED")
        r = self.run_t("pass", str(scouted["id"]), "day=2026-11-05")
        self.assertEqual(r.stdout.strip(), f"Passed on {tracker.one_line(scouted['company'], 80)}.")
        _, d = self.record(scouted["id"])
        self.assertEqual((d["status"], d.get("next_action")), ("PARKED", None))
        self.assertEqual(d["notes"], noted(scouted, "2026-11-05 You passed on it on the page.") + last_todo(scouted, d))
        sent = self.first("Pipeline", "SENT")
        before = sha(self.xlsx)
        for args, why in (((str(sent["id"]),), "so Pass does not fit it and nothing changed."),
                          ((str(scouted["id"]),), "so Pass does not fit it and nothing changed."),  # parked already
                          (("999999",), "no Pipeline or Archive row"),
                          ((str(sent["id"]), "status=PARKED"), "pass takes day"),
                          ((), "pass needs <id>")):
            with self.subTest(args=args):
                r = self.run_t("pass", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(why, r.stderr + r.stdout)
        self.assertEqual(sha(self.xlsx), before)

    def test_round_add_takes_a_room_and_his_words(self):
        room = self.rooms(1)[0]
        self.run_t("round-add", str(room["id"]), "words=Panel with three PMs, Wed 18 Nov.", "day=2026-11-05")
        r = self.run_t("round-add", str(room["id"]), "words=Final with the CEO.", "day=2026-11-06")
        self.assertEqual(r.stdout.strip(), f"Added a round to {tracker.one_line(room['company'], 80)}.")
        _, d = self.record(room["id"])
        self.assertEqual(tracker.parse_rounds(d["rounds"])[-2:], [{"at": "2026-11-05", "said": "Panel with three PMs, Wed 18 Nov.", "by": "you"},
                                                                 {"at": "2026-11-06", "said": "Final with the CEO.", "by": "you"}])
        sent = self.first("Pipeline", "SENT")
        before = sha(self.xlsx)
        self.assertIn("so it has no room to add a round to", self.run_t("round-add", str(sent["id"]), "words=x", ok=False).stderr)
        self.assertIn("Write what the round is first", self.run_t("round-add", str(room["id"]), "words=   ", ok=False).stderr)
        self.assertEqual(sha(self.xlsx), before)

    def test_the_first_round_of_a_room_carries_its_round_on_record_with_its_own_day(self):
        """Rooms rule 2, 4 Nov: a press moves last_update, so the booked round in next_action goes into an empty
        rounds cell first, dated by last_update before the press and by record. Later presses leave it as it is."""
        self.migrate()
        line = "Stage 2 case study sent 14 Oct. Waiting on Globex for the next stage."
        room, other = self.rooms(2)
        self.run_t("update", str(room["id"]), f"next_action={line}", "last_update=2026-10-14", "rounds=")
        self.run_t("round-add", str(room["id"]), "words=Panel with the CPO, Mon 16 Nov 10:00 CET.", "day=2026-11-04")
        self.run_t("round-add", str(room["id"]), "words=Final with the CEO.", "day=2026-11-05")
        _, d = self.record(room["id"])
        self.assertEqual(tracker.parse_rounds(d["rounds"]), [
            {"at": "2026-10-14", "said": line, "by": "record"},
            {"at": "2026-11-04", "said": "Panel with the CPO, Mon 16 Nov 10:00 CET.", "by": "you"},
            {"at": "2026-11-05", "said": "Final with the CEO.", "by": "you"}])
        self.assertEqual((d["next_action"], str(d["last_update"])[:10]), (line, dt.date.today().isoformat()))
        self.run_t("update", str(other["id"]), "next_action=Team interview, Tue 10 Nov.", "last_update=2026-11-03", "rounds=")
        self.run_t("outcome", str(other["id"]), "what=NEXT", "words=Moved to Fri 13 Nov 10:00 CET.", "day=2026-11-04")
        self.assertEqual(tracker.parse_rounds(self.record(other["id"])[1]["rounds"]), [
            {"at": "2026-11-03", "said": "Team interview, Tue 10 Nov.", "by": "record"},
            {"at": "2026-11-04", "said": "Moved to Fri 13 Nov 10:00 CET.", "by": "you"}])
        self.run_t("outcome", str(other["id"]), "what=OFFER")
        self.run_t("update", str(other["id"]), "rounds=")
        self.run_t("round-add", str(other["id"]), "words=Offer call Friday.", "day=2026-11-06")
        self.assertEqual([r["by"] for r in tracker.parse_rounds(self.record(other["id"])[1]["rounds"])], ["record", "you"])  # an offer is a room too

    def test_a_row_that_was_no_room_carries_no_to_do_into_its_rounds(self):
        """Rooms rule 1, 4 Nov: a to-do on a sent row, such as apply before a day, is never a round."""
        self.migrate()
        sent = test_rows.at(self.xlsx, "SENT", 2)
        self.run_t("update", str(sent[0]["id"]), "next_action=Apply on the careers page before 26 Oct.", "rounds=")
        self.run_t("update", str(sent[1]["id"]), "next_action=Prepare user numbers for the interview.", "rounds=")
        self.run_t("outcome", str(sent[0]["id"]), "what=INTERVIEW", "words=Screen with Sam on Tue 10 Nov.", "day=2026-11-04")
        self.run_t("outcome", str(sent[1]["id"]), "what=NEXT", "words=Stage 2 on Mon 16 Nov.", "day=2026-11-04")
        for d, words in zip(sent, ("Screen with Sam on Tue 10 Nov.", "Stage 2 on Mon 16 Nov.")):
            self.assertEqual(tracker.parse_rounds(self.record(d["id"])[1]["rounds"]), [{"at": "2026-11-04", "said": words, "by": "you"}])

    def test_a_reply_or_a_sent_row_that_comes_to_a_room_leaves_its_to_do_behind(self):
        """i19, 5 Nov: An interview invite with no words on a reply or on a sent row, then a round. The old to-do is
        no round, so the round on record never holds it, and the note keeps it."""
        self.migrate()
        todos = {self.first("Pipeline", "REPLIED")["id"]: "Send the screening answers for the second role.",
                 self.first("Pipeline", "SENT")["id"]: "Apply through the portal with the CV by 3 Nov."}
        for i, todo in todos.items():
            with self.subTest(id=i):
                self.run_t("update", str(i), f"next_action={todo}", "rounds=")
                self.run_t("outcome", str(i), "what=INTERVIEW", "day=2026-11-05")
                _, d = self.record(i)
                self.assertEqual((d["status"], d.get("next_action")), ("INTERVIEW", None))
                self.assertTrue(d["notes"].endswith(f"2026-11-05 What happened, Interview. Its to-do until then: {todo}"), d["notes"][-200:])
                self.run_t("round-add", str(i), "words=Call with the client on Thu 12 Nov.", "day=2026-11-05")
                self.assertEqual(tracker.parse_rounds(self.record(i)[1]["rounds"]),
                                 [{"at": "2026-11-05", "said": "Call with the client on Thu 12 Nov.", "by": "you"}])
        # A room keeps its next_action, since it holds the next round, and a press that adds no round carries it into
        # an empty cell with its own day (a Next round with no words once put it on record on the press day, 5 Nov, and
        # not on its own day, 3 Nov).
        room = self.rooms(1)[0]
        line = "Team interview with Ana, Thu 12 Nov 10:00 to 10:30 CET."
        for what in ("NEXT", "ANSWERED"):
            with self.subTest(what=what):
                self.run_t("update", str(room["id"]), f"next_action={line}", "last_update=2026-11-03", "rounds=")
                self.run_t("outcome", str(room["id"]), f"what={what}", "day=2026-11-05")
                _, d = self.record(room["id"])
                self.assertEqual((d["next_action"], tracker.parse_rounds(d["rounds"])), (line, [{"at": "2026-11-03", "said": line, "by": "record"}]))

    def test_a_room_with_no_round_on_record_carries_nothing(self):
        self.migrate()
        rooms = self.rooms(2)
        self.run_t("update", str(rooms[0]["id"]), "next_action=", "rounds=")
        self.run_t("update", str(rooms[1]["id"]), f"next_action={tracker.ANSWERED_NEXT}", "rounds=")
        for d in rooms:
            with self.subTest(id=d["id"]):
                self.run_t("round-add", str(d["id"]), "words=Panel on Wed 18 Nov.", "day=2026-11-04")
                self.assertEqual(tracker.parse_rounds(self.record(d["id"])[1]["rounds"]), [{"at": "2026-11-04", "said": "Panel on Wed 18 Nov.", "by": "you"}])

    def test_an_old_rounds_cell_without_by_still_reads_and_takes_a_new_round(self):
        self.migrate()
        room = self.rooms(1)[0]
        old = '[{"at": "2026-11-03", "said": "Screen with Anna"}]'
        self.run_t("update", str(room["id"]), "next_action=Panel interview on 10 Nov.", f"rounds={old}")
        self.run_t("round-add", str(room["id"]), "words=Final with the CEO.", "day=2026-11-04")
        self.assertEqual(tracker.parse_rounds(self.record(room["id"])[1]["rounds"]), [
            {"at": "2026-11-03", "said": "Screen with Anna"},
            {"at": "2026-11-04", "said": "Final with the CEO.", "by": "you"}])  # the cell had rounds, so nothing is carried

    def test_send_mode_flips_a_role_not_yet_sent_and_leaves_its_day(self):
        src = self.open_radar()
        r = self.run_t("send-mode", src["radar_id"], "mode=you")
        self.assertEqual(r.stdout.strip(), f"How {tracker.one_line(src['company'], 80)} goes in: you send this.")
        self.assertEqual(next(x for x in self.records("Radar") if x["radar_id"] == src["radar_id"])["send_mode"], "you")
        new_id = int(self.run_t("promote", src["radar_id"]).stdout.split()[-1])
        self.assertEqual(self.record(new_id)[1]["send_mode"], "you")  # the flip goes with the row
        scouted = self.first("Pipeline", "SCOUTED")
        self.run_t("send-mode", str(scouted["id"]), "mode=chrome-step")
        _, d = self.record(scouted["id"])
        self.assertEqual((d["send_mode"], d.get("last_update")), ("chrome-step", scouted.get("last_update")))
        sent = self.first("Pipeline", "SENT")
        self.assertIn("so how it goes in is settled", self.run_t("send-mode", str(sent["id"]), "mode=you", ok=False).stderr)
        self.assertIn("mode is one of", self.run_t("send-mode", str(sent["id"]), "mode=fax", ok=False).stderr)

    def test_sent_marks_a_role_he_sent_and_promotes_an_open_radar_row(self):
        src = self.open_radar()
        sender = OWNER.split()[0].lower()  # the owner as the sender, by a made-up name the kit's export leaves as it is
        r = self.run_t("sent", src["radar_id"], "sent_date=2026-11-02", f"submitted_by={sender}", "next_action=None. A reply comes by mail.")
        self.assertEqual(r.stdout.strip(), f"{tracker.one_line(src['company'], 80)} marked sent, 2 Nov.")
        radar = next(x for x in self.records("Radar") if x["radar_id"] == src["radar_id"])
        _, d = self.record(radar["pipeline_id"])
        self.assertEqual((d["status"], str(d["sent_date"])[:10], d["submitted_by"]), ("SENT", "2026-11-02", sender))
        before = sha(self.xlsx)
        self.assertIn("is sent and has no reply yet, so nothing changed.", self.run_t("sent", str(d["id"]), "sent_date=2026-11-02", ok=False).stderr)
        self.assertIn("sent needs sent_date", self.run_t("sent", str(d["id"]), ok=False).stderr)
        self.assertIn("never status", self.run_t("sent", str(d["id"]), "sent_date=2026-11-02", "status=REPLIED", ok=False).stderr)
        self.assertEqual(sha(self.xlsx), before)

    def test_a_date_that_is_no_day_is_refused_before_anything_is_written(self):
        src, room = self.open_radar(), self.rooms(1)[0]
        before = sha(self.xlsx)
        self.assertIn("sent needs sent_date", self.run_t("sent", src["radar_id"], "sent_date=2026-13-45", ok=False).stderr)
        self.assertIn("day is a date", self.run_t("round-add", str(room["id"]), "words=Panel.", "day=2026-02-30", ok=False).stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.assertTrue(tracker.is_day("2026-11-04"))
        self.assertFalse(tracker.is_day("2026-13-45"))
        with self.assertRaises(ValueError):
            tracker.parse_rounds('[{"at": "2026-02-30", "said": "x"}]')

    def test_parse_rounds_reads_only_a_list_of_rounds(self):
        self.assertEqual(tracker.parse_rounds(None), [])
        self.assertEqual(tracker.parse_rounds(""), [])
        self.assertEqual(tracker.parse_rounds('[{"at": "2026-11-04", "said": "a\\nb"}]'), [{"at": "2026-11-04", "said": "a\nb"}])
        both = [{"at": "2026-10-14", "said": "Stage 2.", "by": "record"}, {"at": "2026-11-04", "said": "Panel.", "by": "you"}]
        self.assertEqual(tracker.parse_rounds(tracker.rounds_text(both)), both)  # by is kept as written
        for bad in ("x", "{}", '[{"at": "2026-11-04"}]', '[{"at": 4, "said": "x"}]', '["x"]',
                    '[{"at": "2026-11-04", "said": "x", "by": "them"}]', '[{"at": "2026-11-04", "said": "x", "by": "you", "who": "y"}]', '[{"at": "2026-11-04", "said": "' + "x" * 3001 + '"}]'):
            with self.subTest(bad=bad[:40]):
                with self.assertRaises(ValueError):
                    tracker.parse_rounds(bad)


class CancelledRoundTests(TrackerCase):
    """C2 of T27, 13 Nov: his What happened answer They cancelled or moved it. The role stays at Interview, the round its
    press names (round=, its place in the cell) shows as cancelled with his words and day, no next step names that
    round, every other round stays as it was, and a round added after it is the new day. With no place, the round the
    page shows as next (page_model.next_round). Every room here is a row of this copy, made at Interview by tests/rows.py when the copy holds too few."""

    PANEL = "Panel with the CPO, Mon 16 Nov 10:00 CET."
    MOVED = "They moved it, a new day to come."
    # The shape the breaker of the check of T27 session 3 used: the round on record, Thu 12 Nov, then a final round he
    # added after it
    BOOKED = ("Team interview with Ana, Thu 12 Nov 10:00 to 10:30 CET, Google Meet (moved from 2 Nov). "
              "/interview Acme to prepare.")
    FINAL = "Final round with the CEO on Thu 19 Nov 15:00 CET, Google Meet."

    def setUp(self):
        super().setUp()
        self.migrate()

    def name(self, d):
        return tracker.one_line(d["company"], 80)

    def booked(self, line=PANEL, rounds=""):
        """One room of this copy whose round on record is line, as of 10 Nov, with the rounds cell given."""
        room = test_rows.rooms(self.xlsx, 1)[0]
        self.run_t("update", str(room["id"]), f"next_action={line}", "last_update=2026-11-10", f"rounds={rounds}")
        return self.record(room["id"])[1]

    def test_a_cancel_marks_the_round_on_record_and_the_role_stays_at_interview(self):
        room = self.booked()
        r = self.run_t("outcome", str(room["id"]), "what=CANCELLED", f"words={self.MOVED}", "day=2026-11-12")
        self.assertEqual(r.stdout.strip(), f"Marked the round of {self.name(room)} as cancelled or moved. It stays at Interview.")
        _, d = self.record(room["id"])
        self.assertEqual(d["status"], "INTERVIEW")
        self.assertEqual(tracker.parse_rounds(d["rounds"]), [  # the round on record keeps its own day, then its mark
            {"at": "2026-11-10", "said": self.PANEL, "by": "record", "cancelled": {"at": "2026-11-12", "said": self.MOVED}}])
        self.assertIsNone(d.get("next_action"))  # no line names the cancelled round
        self.assertEqual(d["notes"], noted(room, "2026-11-12 What happened, They cancelled or moved it."))  # one dated line
        # Add an interview gives the new day, after the cancelled round, and it is a round a cancel can mark again
        self.run_t("round-add", str(room["id"]), "words=Panel moved to Thu 19 Nov 10:00 CET.", "day=2026-11-13")
        rounds = tracker.parse_rounds(self.record(room["id"])[1]["rounds"])
        self.assertEqual(rounds[-1], {"at": "2026-11-13", "said": "Panel moved to Thu 19 Nov 10:00 CET.", "by": "you"})
        self.assertTrue(tracker.is_cancelled(rounds[0]))
        self.assertIsNone(tracker.outcome_problem(room["company"], "INTERVIEW", "CANCELLED", row=self.record(room["id"])[1]))

    def test_a_room_with_his_rounds_marks_the_last_and_its_note_keeps_the_old_next_step(self):
        first = [{"at": "2026-10-14", "said": "Stage 2 assessment.", "by": "record"},
                 {"at": "2026-11-04", "said": "Panel with the CPO on Mon 16 Nov.", "by": "you"}]
        room = self.booked("Panel Monday with the CPO and two PMs.", tracker.rounds_text(first))
        self.run_t("outcome", str(room["id"]), "what=CANCELLED", "day=2026-11-12")
        _, d = self.record(room["id"])
        self.assertEqual(tracker.parse_rounds(d["rounds"]), first[:1] + [dict(first[1], cancelled={"at": "2026-11-12", "said": ""})])
        self.assertEqual((d["status"], d.get("next_action")), ("INTERVIEW", None))
        self.assertEqual(d["notes"], noted(room, "2026-11-12 What happened, They cancelled or moved it. "
                                                 "Its next step until then: Panel Monday with the CPO and two PMs."))

    def test_a_line_that_waits_on_them_goes_with_no_note(self):
        room = self.booked("Waiting on them for the panel day.",
                           tracker.rounds_text([{"at": "2026-11-04", "said": "Screen with Sam, Tue 10 Nov.", "by": "you"}]))
        self.run_t("outcome", str(room["id"]), "what=CANCELLED", "words=Called off by mail.", "day=2026-11-12")
        _, d = self.record(room["id"])
        self.assertEqual(d.get("next_action"), None)
        self.assertEqual(d["notes"], noted(room, "2026-11-12 What happened, They cancelled or moved it."))
        self.assertEqual(tracker.parse_rounds(d["rounds"])[-1]["cancelled"], {"at": "2026-11-12", "said": "Called off by mail."})

    def test_a_cancel_that_does_not_fit_is_refused_with_one_plain_line_and_nothing_written(self):
        sent, replied, offer, rejected = (test_rows.at(self.xlsx, s)[0] for s in ("SENT", "REPLIED", "OFFER", "REJECTED"))
        rid = test_rows.radar(self.xlsx)[0]
        empty, answered, twice = test_rows.rooms(self.xlsx, 3)
        self.run_t("update", str(empty["id"]), "next_action=", "rounds=")
        self.run_t("update", str(answered["id"]), f"next_action={tracker.ANSWERED_NEXT}", "rounds=")
        self.run_t("update", str(twice["id"]), f"next_action={self.PANEL}", "rounds=")
        self.run_t("outcome", str(twice["id"]), "what=CANCELLED", "day=2026-11-12")
        before = sha(self.xlsx)
        n = self.name
        for d, why in ((sent, f"{n(sent)} is sent and has no reply yet, so there is no interview to cancel and nothing changed."),
                       (replied, f"{n(replied)} has replied, so there is no interview to cancel and nothing changed."),
                       (offer, f"{n(offer)} has an offer, so there is no interview to cancel and nothing changed."),
                       (rejected, f"{n(rejected)} is rejected, so there is no interview to cancel and nothing changed."),
                       (empty, f"{n(empty)} has no round on record to cancel, so nothing changed."),
                       (answered, f"{n(answered)} has no round on record to cancel, so nothing changed."),
                       (twice, f"Every round of {n(twice)} is cancelled already, so nothing changed.")):
            with self.subTest(status=d["status"], id=d["id"]):
                r = self.run_t("outcome", str(d["id"]), "what=CANCELLED", "words=They cancelled.", ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual((r.stdout, r.stderr.strip()), ("", why))  # one plain line
        r = self.run_t("outcome", rid["radar_id"], "what=CANCELLED", ok=False)
        self.assertEqual(r.stderr.strip(), f"{n(rid)} has no interview to cancel, so nothing changed.")
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])

    def test_a_cancel_marks_the_round_its_press_names_and_a_round_written_after_it_stays(self):
        """The breaker of the check of T27 session 3: the page shows the 12 Nov round as the next one and its press names
        its place, 0. The cancel marks that round, not the 19 Nov final written after it, which stays as it was."""
        rounds = [{"at": "2026-11-03", "said": self.BOOKED, "by": "record"}, {"at": "2026-11-04", "said": self.FINAL, "by": "you"}]
        room = self.booked(self.BOOKED, tracker.rounds_text(rounds))
        words = "The 12 Nov call is off, she is away."
        r = self.run_t("outcome", str(room["id"]), "what=CANCELLED", f"words={words}", "day=2026-11-08", "round=0")
        self.assertEqual(r.stdout.strip(), f"Marked the round of {self.name(room)} as cancelled or moved. It stays at Interview.")
        _, d = self.record(room["id"])
        self.assertEqual(tracker.parse_rounds(d["rounds"]), [dict(rounds[0], cancelled={"at": "2026-11-08", "said": words}), rounds[1]])
        self.assertEqual(d["status"], "INTERVIEW")

    def test_the_final_written_first_stays_when_the_round_written_after_it_is_cancelled(self):
        """The reverse order: the final written first, then the 12 Nov round. The press names place 1, and the final stays."""
        rounds = [{"at": "2026-11-03", "said": self.FINAL, "by": "you"},
                  {"at": "2026-11-04", "said": "Team interview with Ana, Thu 12 Nov 10:00 CET.", "by": "you"}]
        room = self.booked("", tracker.rounds_text(rounds))
        self.run_t("outcome", str(room["id"]), "what=CANCELLED", "day=2026-11-08", "round=1")
        got = tracker.parse_rounds(self.record(room["id"])[1]["rounds"])
        self.assertEqual(got, [rounds[0], dict(rounds[1], cancelled={"at": "2026-11-08", "said": ""})])

    def test_a_cancel_that_names_no_place_marks_the_round_the_page_shows_as_next(self):
        """The recheck of T27 session 3: a cancel with no round=, as a chat runs it, marks the round the page shows as
        the room's next one (page_model.next_round), the 12 Nov round and not the final written after it, as the page's
        press does. A room the page reads with no round on takes no cancel, and its line says so."""
        rounds = [{"at": "2026-11-03", "said": self.BOOKED, "by": "record"}, {"at": "2026-11-04", "said": self.FINAL, "by": "you"}]
        room = self.booked(self.BOOKED, tracker.rounds_text(rounds))
        r = self.run_t("outcome", str(room["id"]), "what=CANCELLED", "day=2026-11-08")
        self.assertEqual(r.stdout.strip(), f"Marked the round of {self.name(room)} as cancelled or moved. It stays at Interview.")
        got = tracker.parse_rounds(self.record(room["id"])[1]["rounds"])
        self.assertEqual(got, [dict(rounds[0], cancelled={"at": "2026-11-08", "said": ""}), rounds[1]])
        # a round not marked, written before the marked one and naming a day gone: the page reads no round on
        past = [{"at": "2026-11-03", "said": "Screen with Sam, Tue 3 Nov.", "by": "you"},
                {"at": "2026-11-04", "said": self.PANEL, "by": "you", "cancelled": {"at": "2026-11-05", "said": ""}}]
        off = self.booked("", tracker.rounds_text(past))
        before = sha(self.xlsx)
        r = self.run_t("outcome", str(off["id"]), "what=CANCELLED", "day=2026-11-08", ok=False)
        self.assertEqual(r.stderr.strip(), f"{self.name(off)} has no round on to cancel now, so nothing changed.")
        self.assertEqual(tracker.outcome_problem(off["company"], "INTERVIEW", "CANCELLED", row=off, day="2026-11-08"),
                         f"{self.name(off)} has no round on to cancel now, so nothing changed")
        self.assertEqual(sha(self.xlsx), before)

    def test_a_place_out_of_range_or_marked_already_is_refused_and_no_place_marks_the_round_the_page_shows(self):
        rounds = [{"at": "2026-11-03", "said": "Screen with Sam, Tue 10 Nov.", "by": "you"},
                  {"at": "2026-11-04", "said": self.PANEL, "by": "you", "cancelled": {"at": "2026-11-05", "said": ""}}]
        room = self.booked("", tracker.rounds_text(rounds))
        n, i = self.name(room), str(room["id"])
        before = sha(self.xlsx)
        for args, why in ((("what=CANCELLED", "round=2"), f"{n} has no such round on record, so nothing changed."),
                          (("what=CANCELLED", "round=1"), f"That round of {n} is cancelled already, so nothing changed."),
                          (("what=NEXT", "words=Final round on Thu 19 Nov.", "round=0"),
                           "Only They cancelled or moved it names a round, so nothing changed."),
                          (("what=CANCELLED", "round=first"), "round is the place of a round in its cell, a whole number from 0")):
            with self.subTest(args=args):
                r = self.run_t("outcome", i, *args, "day=2026-11-08", ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual((r.stdout, r.stderr.strip()), ("", why))  # one plain line
        self.assertEqual(sha(self.xlsx), before)
        # no place, as a chat runs it: the round the page shows as next, the screen of 10 Nov
        r = self.run_t("outcome", i, "what=CANCELLED", "day=2026-11-08", "round=")
        self.assertEqual(r.stdout.strip(), f"Marked the round of {n} as cancelled or moved. It stays at Interview.")
        got = tracker.parse_rounds(self.record(i)[1]["rounds"])
        self.assertEqual(got, [dict(rounds[0], cancelled={"at": "2026-11-08", "said": ""}), rounds[1]])
        r = self.run_t("outcome", i, "what=CANCELLED", "day=2026-11-09", ok=False)
        self.assertEqual(r.stderr.strip(), f"Every round of {n} is cancelled already, so nothing changed.")
        # the check of a press asks the same: the place, the day and the row as it stands
        d = self.record(i)[1]
        self.assertEqual(tracker.outcome_problem(d["company"], "INTERVIEW", "CANCELLED", row=d, at="0", day="2026-11-09"),
                         f"That round of {n} is cancelled already, so nothing changed")
        self.assertEqual(tracker.outcome_problem(d["company"], "INTERVIEW", "REJECTED", at="1"),
                         "Only They cancelled or moved it names a round, so nothing changed")
        self.assertIsNone(tracker.outcome_problem(d["company"], "INTERVIEW", "REJECTED", at=""))
        self.assertEqual(self.leftovers(), [])

    def test_the_mark_reads_and_a_mark_of_another_shape_does_not(self):
        good = [{"at": "2026-11-04", "said": "Panel.", "by": "you", "cancelled": {"at": "2026-11-12", "said": ""}},
                {"at": "2026-11-13", "said": "Panel again."}]
        self.assertEqual(tracker.parse_rounds(tracker.rounds_text(good)), good)
        for mark in ({"at": "12 Nov", "said": ""}, {"at": "2026-11-12"}, {"at": "2026-11-12", "said": "", "by": "you"},
                     {"at": "2026-11-12", "said": "x" * 3001}, "2026-11-12", True):
            with self.subTest(mark=str(mark)[:30]):
                with self.assertRaises(ValueError):
                    tracker.parse_rounds(tracker.rounds_text([{"at": "2026-11-04", "said": "Panel.", "cancelled": mark}]))


class QueueRowsTests(TrackerCase):
    def test_queue_rows_is_the_one_rule_the_queue_command_prints(self):
        test_rows.built(self.xlsx)  # one of each the rule sorts: a link, parked for him, and no link
        test_rows.built(self.xlsx, parked=True)
        test_rows.built(self.xlsx, link=False)
        wb = self.wb()
        ready, parked, no_url = tracker.queue_rows(wb)
        self.assertTrue(ready and parked and no_url)
        self.assertTrue(all(d.get("apply_url") and str(d["status"]).upper() == "BUILT" for d in ready))
        self.assertTrue(all(not d.get("apply_url") for d in no_url))
        self.assertTrue(all(str(d["next_action"]).upper().startswith("YOURS:") for d in parked))
        printed = self.run_t("queue").stdout.splitlines()
        self.assertEqual([x.split(" | ")[0] for x in printed], [str(d["id"]) for d in ready])
        self.assertEqual(tracker.queue_rows(wb, via="no such channel at all"), ([], [], []))

    def test_a_row_he_sends_himself_is_parked_and_never_queued(self):
        """Applications apps-4, 4 Nov: his flip You send this holds, so Submit the queue never submits that role."""
        picks = test_rows.built(self.xlsx, 4)  # four built rows the queue holds, each with its link
        modes = ("you", "email", "chrome-step", "")
        for d, mode in zip(picks, modes):
            self.run_t("update", str(d["id"]), f"send_mode={mode}")
        ready, parked, _ = tracker.queue_rows(self.wb())
        ids = lambda ds: {str(d["id"]) for d in ds}  # noqa: E731
        mine = [str(d["id"]) for d in picks]
        self.assertTrue({mine[0], mine[1]} <= ids(parked))
        self.assertFalse({mine[0], mine[1]} & ids(ready))
        self.assertTrue({mine[2], mine[3]} <= ids(ready))
        r = self.run_t("queue")
        printed = {x.split(" | ")[0] for x in r.stdout.splitlines()}
        self.assertFalse({mine[0], mine[1]} & printed)
        self.assertIn("rows he sends himself left out", r.stderr)
        self.assertIn(mine[0], r.stderr)


class SweepFloorTests(TrackerCase):
    def test_a_no_response_days_under_its_floor_closes_nothing(self):
        """Settings H1, 4 Nov: a stray 0 would move every sent role to Archive. controls.py refuses it, and a hand edit stops here."""
        text, n = re.subn(r"(?m)^no_response_days = \d+", "no_response_days = 0", self.controls.read_text(encoding="utf-8"))
        self.assertEqual(n, 1)
        self.controls.write_text(text, encoding="utf-8")  # by hand, since controls.py set refuses a 0
        before = sha(self.xlsx)
        r = self.run_t("sweep", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("under its floor of 14 days, so the sweep closed nothing", r.stderr)
        self.assertEqual(sha(self.xlsx), before)


# The hidden issues task (T27), 12 Nov: commands no test ran. Each test below runs one on its own copy, with
# TRACKER_XLSX at it, and checks what it printed and what it wrote.

class SweepMoveTests(TrackerCase):
    """The sweep each session start runs, his rule of 11 Sep: a role sent with no news for replies.no_response_days,
    30 on this copy, closes as NO RESPONSE and moves to Archive. Until 12 Nov a test ran only its floor."""

    # the last is a formula over its own row. next_action goes since 13 Nov, its to-do into the notes (EndedRoleTests)
    MOVE_WRITES = ("status", "last_update", "notes", "next_action", "days_since_sent")

    def sheets(self):
        wb = self.wb()
        return {"sha": sha(self.xlsx), "head": tracker.cols_for(wb["Pipeline"]), "archive head": tracker.cols_for(wb["Archive"]),
                "Pipeline": tracker.rows(wb["Pipeline"]), "Archive": tracker.rows(wb["Archive"])}

    def swept(self, today):
        """Three rows dated from today, then a dry run, a sweep and a second sweep, with what each printed."""
        self.run_t("sweep")  # what the copy itself holds past 30 days closes first, so the one stale row after it is made here
        late, near = test_rows.at(self.xlsx, "SENT", 2)
        heard = test_rows.at(self.xlsx, "REPLIED")[0]  # news came, so it never closes, however old its send
        for d, days in ((late, 30), (near, 29), (heard, 60)):
            self.run_t("update", str(d["id"]), f"sent_date={today - dt.timedelta(days=days)}")
        got = {"ids": (late["id"], near["id"], heard["id"]), "before": self.sheets()}
        got["dry"] = self.run_t("sweep", "--dry-run")
        got["after dry"] = sha(self.xlsx)
        got["sweep"] = self.run_t("sweep")
        got["after"] = self.sheets()
        got["again"] = self.run_t("sweep")
        got["after again"] = sha(self.xlsx)
        return got

    def test_only_the_role_30_days_past_its_send_moves_to_archive_with_its_note_and_every_column(self):
        today, got = self.one_day(self.swept)
        late, near, heard = got["ids"]
        before, after = got["before"], got["after"]
        row = {d["id"]: d for d in before["Pipeline"]}[late]
        said = f"{late} | {row['company']} | {row['role']} | sent {today - dt.timedelta(days=30)}"
        self.assertEqual(got["dry"].stdout.splitlines(), [f"would close: {said}", "1 row(s) past 30 days with no news"])
        self.assertEqual(got["after dry"], before["sha"])  # a dry run writes nothing
        self.assertEqual(got["sweep"].stdout.splitlines(), [f"closed: {said}", "1 row(s) moved to Archive as NO RESPONSE"])
        # exactly that row leaves Pipeline and lands at the end of Archive: the role at 29 days and the one with news stay
        self.assertEqual([d["id"] for d in after["Pipeline"]], [d["id"] for d in before["Pipeline"] if d["id"] != late])
        self.assertEqual([d["id"] for d in after["Archive"]], [d["id"] for d in before["Archive"]] + [late])
        kept = {d["id"]: d for d in after["Pipeline"]}
        self.assertEqual((str(kept[near]["status"]).upper(), str(kept[heard]["status"]).upper()), ("SENT", "REPLIED"))
        # it keeps every column of Pipeline, and the move writes only its status, its day, its note and its formula
        moved = {d["id"]: d for d in after["Archive"]}[late]
        self.assertTrue(set(before["head"]) <= set(after["archive head"]))
        same = [k for k in before["head"] if k not in self.MOVE_WRITES]
        self.assertEqual({k: moved.get(k) for k in same}, {k: row.get(k) for k in same})
        self.assertEqual(moved["status"], "NO RESPONSE")
        self.assertEqual(tracker.parse_date(moved["last_update"]), today)
        line = f"{today}: auto-closed NO RESPONSE after 30 days with no news (rule 2026-09-11). Reopen with update if they reply."
        self.assertEqual(moved["notes"], f"{row.get('notes') or ''} | {line}".strip(" |") + last_todo(row, moved))
        self.assertIsNone(moved.get("next_action"))
        sent = get_column_letter(after["archive head"].index("sent_date") + 1)
        self.assertEqual(moved["days_since_sent"], f'=IF({sent}{moved["_row"]}="","",TODAY()-{sent}{moved["_row"]})')

        def cells(rows):  # each row by its id, with the formula over its own place left out
            return {d["id"]: {k: v for k, v in d.items() if k not in ("_row", "days_since_sent")} for d in rows}

        was, now = cells(before["Pipeline"] + before["Archive"]), cells(after["Pipeline"] + after["Archive"])
        self.assertEqual([i for i in now if i != late and now[i] != was[i]], [])  # every other row holds what it held
        self.assertEqual(got["again"].stdout.splitlines(), ["0 row(s) past 30 days with no news"])
        self.assertEqual(got["after again"], after["sha"])  # a second sweep closes nothing and writes nothing
        self.assertEqual(self.leftovers(), [])


class DueTests(TrackerCase):
    """tracker.py due, which runs only when he asks: each sent role whose follow-up day has come. It writes nothing."""

    def due(self, today):
        now, later = test_rows.at(self.xlsx, "SENT", 2)
        heard = test_rows.at(self.xlsx, "REPLIED")[0]  # a role with news is never due, however old its day
        for d, days in ((now, 0), (later, -1), (heard, 10)):
            self.run_t("update", str(d["id"]), f"follow_up_due={today - dt.timedelta(days=days)}")
        before = sha(self.xlsx)
        r = self.run_t("due")
        return {"ids": (now["id"], later["id"], heard["id"]), "printed": r.stdout.splitlines(), "before": before,
                "after": sha(self.xlsx), "Pipeline": self.records("Pipeline")}

    def test_due_lists_each_sent_role_whose_day_has_come_and_writes_nothing(self):
        today, got = self.one_day(self.due)
        now, later, heard = got["ids"]
        d = {x["id"]: x for x in got["Pipeline"]}[now]
        self.assertIn(f"{now} | {d['company']} | {d['role']} | sent {tracker.parse_date(d.get('sent_date'))} | due {today} (0d overdue)",
                      got["printed"])

        def has_come(x):
            f = tracker.parse_date(x.get("follow_up_due"))
            return str(x.get("status")).upper() == "SENT" and isinstance(f, dt.date) and f <= today

        printed = [x.split(" | ")[0] for x in got["printed"]]
        self.assertEqual(printed, [str(x["id"]) for x in got["Pipeline"] if has_come(x)])  # each one, in the sheet's order
        self.assertIn(str(now), printed)
        self.assertNotIn(str(later), printed)  # its day is tomorrow
        self.assertNotIn(str(heard), printed)
        self.assertTrue(all(re.fullmatch(r".+ \| due \d{4}-\d{2}-\d{2} \(\d+d overdue\)", x) for x in got["printed"]), got["printed"])
        self.assertEqual(got["after"], got["before"])


# C4 of the hidden issues task (T27), session 3, 13 Nov: a role that ends leaves no old next step. A role he closed
# with It ended kept a next step that still said to prepare for the interview.

class EndingSetTests(unittest.TestCase):
    """FINAL_STATUSES is the one set of statuses that end a role, held against the words a refusal says each status
    in, the answers of What happened, Pass, the sweep and the page's Ended list."""

    def test_the_ending_set_is_every_status_that_closes_a_role(self):
        import page_model
        ends = tracker.FINAL_STATUSES
        self.assertEqual(ends, {"REJECTED", "WITHDRAWN", "CLOSED", "NO RESPONSE", "PARKED", "HIRED", "OFFER DECLINED"})
        self.assertEqual(set(tracker.STATUS_PHRASES), set(tracker.STATUSES))  # every status has its words, the ending ones too
        self.assertLessEqual(ends, set(tracker.STATUSES))
        sets = {what: to for what, (to, _, _) in tracker.OUTCOMES.items()}
        self.assertEqual({what for what, to in sets.items() if to in ends}, {"REJECTED", "WITHDRAWN", "ENDED"})
        self.assertTrue(all(to is None or to in tracker.STATUSES for to in sets.values()))
        self.assertIn("PARKED", ends)  # Pass
        self.assertIn("NO RESPONSE", ends)  # the sweep
        self.assertFalse(ends & set(tracker.PASS_FROM + tracker.NOT_SENT + tracker.ROOMS + tracker.THEIR_NEWS))  # roles that go on
        closed = {s for s, stage in page_model.STATUS_STAGE.items() if stage in ("rejected", "noresponse", "closed")}
        self.assertEqual(closed, ends)  # the page lists the same roles as ended


class EndNextStepTests(unittest.TestCase):
    """end_next_step on its own: the one rule each write that ends a role runs, write_update for every command and the
    sweep for its move to NO RESPONSE. It reads the row as it stood and changes only the write."""

    TODO = "Send the case study to Ada, then book the call."

    def ended(self, row, kv):
        kv = dict(kv)
        tracker.end_next_step(dict({"company": "Acme Made", "notes": "Made note."}, **row), kv)
        return kv

    def test_a_to_do_moves_into_the_notes_as_one_dated_line_and_the_cell_is_cleared(self):
        self.assertEqual(self.ended({"status": "SENT", "next_action": self.TODO}, {"status": "REJECTED", "last_update": "2026-11-13"}),
                         {"status": "REJECTED", "last_update": "2026-11-13", "next_action": "",
                          "notes": f"Made note. | 2026-11-13 Its last to-do: {self.TODO}"})
        got = self.ended({"status": "INTERVIEW", "next_action": "Panel on Tue\n10 Nov with the CPO. "},
                         {"status": "CLOSED", "last_update": "2026-11-13", "notes": "Made note. | 2026-11-12 What happened, Ended."})
        self.assertEqual(got["notes"], "Made note. | 2026-11-12 What happened, Ended. | 2026-11-13 Its last to-do: Panel on Tue 10 Nov with the CPO.")
        self.assertEqual(got["next_action"], "")
        for status in sorted(tracker.FINAL_STATUSES):
            with self.subTest(status=status):
                got = self.ended({"status": "SENT", "next_action": self.TODO}, {"status": status, "last_update": "2026-11-13"})
                self.assertEqual((got["next_action"], got["notes"]), ("", f"Made note. | 2026-11-13 Its last to-do: {self.TODO}"))

    def test_a_line_that_waits_on_them_goes_with_no_note(self):
        for line in (tracker.ANSWERED_NEXT, "None", "Awaiting response.", "Waiting on Ada for the next stage.", "On hold until January."):
            with self.subTest(line=line):
                self.assertEqual(self.ended({"status": "SENT", "next_action": line}, {"status": "REJECTED", "last_update": "2026-11-13"}),
                                 {"status": "REJECTED", "last_update": "2026-11-13", "next_action": ""})

    def test_an_empty_next_step_in_the_write_still_keeps_the_to_do(self):
        got = self.ended({"status": "SCOUTED", "next_action": self.TODO}, {"status": "PARKED", "next_action": "", "last_update": "2026-11-05"})
        self.assertEqual((got["next_action"], got["notes"]), ("", f"Made note. | 2026-11-05 Its last to-do: {self.TODO}"))

    def test_the_line_takes_today_when_the_write_has_no_day(self):
        before = dt.date.today().isoformat()
        got = self.ended({"status": "SENT", "next_action": self.TODO}, {"status": "REJECTED"})
        self.assertIn(got["notes"], [f"Made note. | {day} Its last to-do: {self.TODO}" for day in (before, dt.date.today().isoformat())])

    def test_it_leaves_the_write_as_it_is_when_no_role_ends(self):
        day = {"last_update": "2026-11-13"}
        for row, kv in (({"status": "SENT", "next_action": self.TODO}, dict(day, status="REPLIED")),  # the role goes on
                        ({"status": "SENT", "next_action": self.TODO}, dict(day, notes="A note.")),  # the write sets no status
                        ({"status": "REJECTED", "next_action": self.TODO}, dict(day, status="REJECTED")),  # closed before this write
                        ({"status": "NO RESPONSE", "next_action": self.TODO}, dict(day, status="REJECTED")),  # closed before it too
                        ({"status": "SENT", "next_action": self.TODO}, dict(day, status="REJECTED", next_action="Ask for feedback.")),  # its line wins
                        ({"status": "SENT", "next_action": "  "}, dict(day, status="REJECTED")),  # nothing to move
                        ({"status": "SENT"}, dict(day, status="WITHDRAWN"))):
            with self.subTest(row=row, kv=kv):
                self.assertEqual(self.ended(row, kv), kv)

    def test_notes_too_long_for_one_cell_stop_the_write(self):
        row = {"company": "Acme Made", "status": "SENT", "next_action": self.TODO, "notes": "x" * (tracker.CELL_MAX - 20)}
        with self.assertRaises(SystemExit) as e:
            tracker.end_next_step(row, {"status": "REJECTED", "last_update": "2026-11-13"})
        self.assertEqual(e.exception.code, "The notes of Acme Made are too long for one cell, so nothing changed.")


class EndedRoleTests(TrackerCase):
    """Each path that ends a role, run as a command on the copy: What happened's Rejected, Withdrawn and It ended, Pass,
    update status= and the sweep. Each leaves next_action empty and its to-do in the notes, after the line the write
    adds. A row closed before the write keeps its cell, since no old row is rewritten. Every row is made here."""

    TODO = EndNextStepTests.TODO

    def make(self, status, next_action=TODO, notes="Made note."):
        fields = {"notes": notes}
        if next_action:
            fields["next_action"] = next_action
        return test_rows.made(self.xlsx, 1, status, **fields)[0]

    def now(self, row):
        """The row as it stands after the write, and the day of the write."""
        _, d = self.record(row["id"])
        return d, str(d["last_update"])[:10]

    def test_each_answer_that_ends_a_role_moves_its_to_do_into_the_notes(self):
        for what, start in (("REJECTED", "SENT"), ("REJECTED", "REPLIED"), ("REJECTED", "INTERVIEW"), ("REJECTED", "OFFER"),
                            ("WITHDRAWN", "SENT"), ("WITHDRAWN", "INTERVIEW"), ("ENDED", "SENT"), ("ENDED", "OFFER")):
            with self.subTest(what=what, start=start):
                row = self.make(start)
                self.run_t("outcome", str(row["id"]), f"what={what}", "words=They chose someone else.", "day=2026-11-03")
                d, day = self.now(row)
                to, _, label = tracker.OUTCOMES[what]
                self.assertEqual((d["status"], d.get("next_action")), (to, None))
                self.assertEqual(d["notes"], f"Made note. | 2026-11-03 What happened, {label}: They chose someone else. | {day} Its last to-do: {self.TODO}")

    def test_pass_moves_its_to_do_into_the_notes(self):
        for start in tracker.PASS_FROM:
            with self.subTest(start=start):
                row = self.make(start)
                self.run_t("pass", str(row["id"]), "day=2026-11-05")
                d, day = self.now(row)
                self.assertEqual((d["status"], d.get("next_action")), ("PARKED", None))
                self.assertEqual(d["notes"], f"Made note. | 2026-11-05 You passed on it on the page. | {day} Its last to-do: {self.TODO}")

    def test_an_update_that_ends_a_role_moves_its_to_do_after_the_notes_it_writes(self):
        for start, args, notes, status in (("OFFER", ("status=HIRED",), "Made note.", "HIRED"),
                                           ("OFFER", ("status=offer declined",), "Made note.", "OFFER DECLINED"),
                                           ("SENT", ("status=NO RESPONSE",), "Made note.", "NO RESPONSE"),
                                           ("BUILT", ("status=CLOSED", "notes=Their mail of 12 Nov."), "Their mail of 12 Nov.", "CLOSED"),
                                           ("SCOUTED", ("status=PARKED", "next_action="), "Made note.", "PARKED"),
                                           ("INTERVIEW", ("status=WITHDRAWN",), "Made note.", "WITHDRAWN"),
                                           ("REPLIED", ("status=REJECTED",), "Made note.", "REJECTED")):
            with self.subTest(start=start, args=args):
                row = self.make(start)
                self.run_t("update", str(row["id"]), *args)
                d, day = self.now(row)
                self.assertEqual((d["status"], d.get("next_action")), (status, None))
                self.assertEqual(d["notes"], f"{notes} | {day} Its last to-do: {self.TODO}")

    def test_a_next_step_the_write_sets_wins(self):
        row = self.make("SENT")
        self.run_t("update", str(row["id"]), "status=REJECTED", "next_action=Ask for feedback in March.")
        d, _ = self.now(row)
        self.assertEqual((d["status"], d["next_action"], d["notes"]), ("REJECTED", "Ask for feedback in March.", "Made note."))

    def test_a_line_that_waits_on_them_or_no_line_leaves_no_note(self):
        for line in (tracker.ANSWERED_NEXT, "Awaiting response.", "Waiting on Ada for the next stage.", ""):
            with self.subTest(line=line):
                row = self.make("SENT", next_action=line)
                self.run_t("outcome", str(row["id"]), "what=REJECTED", "day=2026-11-03")
                d, _ = self.now(row)
                self.assertEqual((d["status"], d.get("next_action"), d["notes"]),
                                 ("REJECTED", None, "Made note. | 2026-11-03 What happened, Rejected."))

    def test_a_row_closed_before_the_write_keeps_its_cell(self):
        """No old row is rewritten. A write on a row closed before it, such as a rejection that comes after the sweep
        closed the role, leaves its next_action as it stood. Its record carries that line as history (map_work)."""
        rejected = self.make("REJECTED")
        self.run_t("update", str(rejected["id"]), "status=REJECTED", "notes=Made note again.")
        quiet = self.make("NO RESPONSE")
        self.run_t("archive", str(quiet["id"]))
        self.run_t("outcome", str(quiet["id"]), "what=REJECTED", "day=2026-11-03")
        closed = self.make("CLOSED")
        self.run_t("update", str(closed["id"]), "notes=A note of his.")
        got = [self.now(d)[0] for d in (rejected, quiet, closed)]
        self.assertEqual([(d["status"], d["next_action"], d["notes"]) for d in got],
                         [("REJECTED", self.TODO, "Made note again."),
                          ("REJECTED", self.TODO, "Made note. | 2026-11-03 What happened, Rejected."),
                          ("CLOSED", self.TODO, "A note of his.")])
        self.assertEqual(self.record(quiet["id"])[0], "Archive")

    def test_the_sweep_moves_a_to_do_into_the_notes_and_keeps_every_other_column(self):
        def act(today):
            self.run_t("sweep")  # what the copy itself holds past 30 days closes first, so the rows made here are the stale ones
            made = {"to-do": self.make("SENT"), "waits": self.make("SENT", next_action=tracker.ANSWERED_NEXT),
                    "none": self.make("SENT", next_action="")}
            for d in made.values():
                self.run_t("update", str(d["id"]), f"sent_date={today - dt.timedelta(days=31)}")
            before = {k: self.record(d["id"])[1] for k, d in made.items()}
            said = self.run_t("sweep").stdout
            return before, {k: self.record(d["id"]) for k, d in made.items()}, said, tracker.cols_for(self.wb()["Pipeline"])

        today, (before, after, said, head) = self.one_day(act)
        self.assertTrue(said.endswith("3 row(s) moved to Archive as NO RESPONSE\n"), said)
        line = f"{today}: auto-closed NO RESPONSE after 30 days with no news (rule 2026-09-11). Reopen with update if they reply."
        notes = {"to-do": f"Made note. | {line} | {today} Its last to-do: {self.TODO}",
                 "waits": f"Made note. | {line}", "none": f"Made note. | {line}"}
        kept = [c for c in head if c not in SweepMoveTests.MOVE_WRITES]
        for k, (sheet, d) in after.items():
            with self.subTest(row=k):
                self.assertEqual((sheet, d["status"], d.get("next_action"), d["notes"]), ("Archive", "NO RESPONSE", None, notes[k]))
                self.assertEqual({c: d.get(c) for c in kept}, {c: before[k].get(c) for c in kept})  # every other column as it was

    def test_notes_too_long_for_one_cell_stop_each_path_and_write_nothing(self):
        row = self.make("SENT", notes="x" * (tracker.CELL_MAX - 60))  # room for the answer's line, and none for the to-do
        name = tracker.one_line(row["company"], 80)
        before = sha(self.xlsx)
        r = self.run_t("outcome", str(row["id"]), "what=REJECTED", "day=2026-11-03", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stderr, f"The notes of {name} are too long for one cell, so nothing changed.\n")
        self.assertEqual(sha(self.xlsx), before)

        def act(today):
            self.run_t("sweep")
            line = f"{today}: auto-closed NO RESPONSE after 30 days with no news (rule 2026-09-11). Reopen with update if they reply."
            stale = self.make("SENT", notes="x" * (tracker.CELL_MAX - len(line) - 13))  # room for the sweep's line, and none for the to-do
            self.run_t("update", str(stale["id"]), f"sent_date={today - dt.timedelta(days=31)}")
            was = sha(self.xlsx)
            return stale, was, self.run_t("sweep", ok=False), sha(self.xlsx)

        _, (stale, was, swept, now) = self.one_day(act)
        self.assertNotEqual(swept.returncode, 0)
        self.assertEqual(swept.stderr, f"The notes of {tracker.one_line(stale['company'], 80)} are too long for one cell, so nothing changed.\n")
        self.assertEqual(swept.stdout, "")  # it closed nothing, so no line says a role closed
        self.assertEqual(now, was)
        self.assertEqual(self.leftovers(), [])

    def test_no_path_that_ends_a_role_adds_a_closed_row_with_a_to_do(self):
        """The plan's Done for C4, on this copy: the count of closed rows that hold a to-do does not grow, whichever path
        ends a role."""
        def count():
            return sum(1 for s in ("Pipeline", "Archive") for d in self.records(s)
                       if str(d.get("status") or "").strip().upper() in tracker.FINAL_STATUSES
                       and tracker.one_line(d.get("next_action")) and not tracker.THEIR_MOVE.match(str(d.get("next_action"))))

        def act(today):
            self.run_t("sweep")
            was = count()
            rows = [self.make(s) for s in ("SENT", "SENT", "INTERVIEW", "TO BUILD", "OFFER", "SENT")]
            for d, (command, *args) in zip(rows, (("outcome", "what=REJECTED"), ("outcome", "what=WITHDRAWN"), ("outcome", "what=ENDED"),
                                                  ("pass",), ("update", "status=HIRED"))):
                self.run_t(command, str(d["id"]), *args)
            self.run_t("update", str(rows[-1]["id"]), f"sent_date={today - dt.timedelta(days=31)}")
            self.run_t("sweep")
            return was, count(), [self.record(d["id"])[1]["status"] for d in rows]

        _, (was, now, ended) = self.one_day(act)
        self.assertEqual(ended, ["REJECTED", "WITHDRAWN", "CLOSED", "PARKED", "HIRED", "NO RESPONSE"])
        self.assertEqual(now, was)


class LinkCellTests(TrackerCase):
    """A cell that holds a link, 12 Nov: update <id> cv_file= printed an empty value, and the next read brought the link
    back as the value, since openpyxl gives a cell with a link and no value its link. A link column's link follows its
    value now. Emptying a cell drops its link, and a value that is no link drops the old one."""

    LINKS = sorted((tracker.URL_COLS | tracker.FILE_COLS) & set(tracker.PIPELINE_COLS))

    def cell(self, rid, col):
        ws = self.wb()["Pipeline"]
        _, d = self.record(rid)
        return ws.cell(row=d["_row"], column=tracker.cols_for(ws).index(col) + 1)

    def test_emptying_a_cell_drops_its_link_in_every_link_column(self):
        self.migrate()
        links = {c: f"https://jobs.example.com/made/{c}" if c in tracker.URL_COLS else f"cv/zz_made_{c}.pdf" for c in self.LINKS}
        row = test_rows.made(self.xlsx, 1, "BUILT", **links)[0]
        self.assertEqual([c for c in self.LINKS if self.cell(row["id"], c).hyperlink is None], [])  # each was written as a link
        self.run_t("update", str(row["id"]), *[f"{c}=" for c in self.LINKS])
        _, d = self.record(row["id"])
        self.assertEqual({c: d.get(c) for c in self.LINKS}, dict.fromkeys(self.LINKS))
        self.assertEqual([c for c in self.LINKS if self.cell(row["id"], c).hyperlink is not None], [])
        shown = self.run_t("show", str(row["id"])).stdout.splitlines()
        self.assertEqual([x for x in shown if x.split(":")[0] in self.LINKS], [])

    def test_a_value_that_is_no_link_drops_the_old_link(self):
        self.migrate()
        row = test_rows.made(self.xlsx, 1, "BUILT", posting_url="https://jobs.example.com/made/old")[0]
        self.run_t("update", str(row["id"]), "posting_url=See the mail of 12 Nov.")
        _, d = self.record(row["id"])
        self.assertEqual(d["posting_url"], "See the mail of 12 Nov.")
        self.assertIsNone(self.cell(row["id"], "posting_url").hyperlink)
        self.run_t("update", str(row["id"]), "posting_url=https://jobs.example.com/made/new")
        self.assertEqual(self.cell(row["id"], "posting_url").hyperlink.target, "https://jobs.example.com/made/new")

    def test_set_cell_drops_the_link_of_every_link_column_on_any_sheet(self):
        cols = sorted(tracker.URL_COLS | tracker.FILE_COLS)  # Radar's two searches and History's path among them
        path = self.dir / "links.xlsx"
        wb = Workbook()
        wb.active.append(cols)
        for c in cols:
            tracker.set_cell(wb.active, 2, c, f"https://jobs.example.com/made/{c}" if c in tracker.URL_COLS else f"cv/zz_made_{c}.pdf")
        wb.save(path)
        wb = load_workbook(path)
        self.assertEqual([c for c in cols if wb.active.cell(row=2, column=cols.index(c) + 1).hyperlink is None], [])
        for c in cols:
            tracker.set_cell(wb.active, 2, c, "")
        wb.save(path)
        ws = load_workbook(path).active
        self.assertEqual({c: ws.cell(row=2, column=cols.index(c) + 1).value for c in cols}, dict.fromkeys(cols))
        self.assertEqual([c for c in cols if ws.cell(row=2, column=cols.index(c) + 1).hyperlink is not None], [])


class ProtocolTests(TrackerCase):
    """The standing rules of the Protocol sheet. protocol-set adds a rule, or replaces the one of the same name, in capitals
    or not, and protocol-del removes one. Each prints one line, and every other rule stays as it was, in its place."""

    def rules(self):
        return [(d.get("rule"), d.get("set_on"), d.get("detail")) for d in self.records("Protocol")]

    def test_protocol_set_adds_a_rule_then_replaces_it_by_its_name_in_any_case(self):
        before, day = self.rules(), dt.date.today()
        r = self.run_t("protocol-set", "rule=Zz Made Rule", "detail=Made for a test. It says one thing.")
        self.assertEqual(r.stdout, "added protocol rule: Zz Made Rule\n")
        added = self.rules()
        set_on = {rule: on for rule, on, _ in added}["Zz Made Rule"]
        self.assertIn(set_on, (day.isoformat(), dt.date.today().isoformat()))  # set today, when the call names no day
        self.assertEqual(added, before + [("Zz Made Rule", set_on, "Made for a test. It says one thing.")])
        r = self.run_t("protocol-set", "rule=zz made RULE", "detail=Its new words.", "set_on=2026-11-01")
        self.assertEqual(r.stdout, "replaced protocol rule: zz made RULE\n")
        self.assertEqual(self.rules(), before + [("zz made RULE", "2026-11-01", "Its new words.")])
        self.assertIn("## zz made RULE (2026-11-01)\nIts new words.\n", self.run_t("protocol").stdout)

    def test_protocol_set_needs_a_rule_and_its_words_and_writes_nothing_without_them(self):
        before = sha(self.xlsx)
        for args in (("rule=Zz Made Rule",), ("detail=Words with no rule.",), ("rule=", "detail=Words.")):
            with self.subTest(args=args):
                r = self.run_t("protocol-set", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('protocol-set needs rule="..." detail="..."', r.stderr)
        self.assertEqual(sha(self.xlsx), before)

    def test_protocol_del_removes_the_rule_of_that_name_in_any_case_and_keeps_the_rest_in_order(self):
        test_rows.protocol(self.xlsx, ["Zz Made Rule One", "Zz Made Rule Two"])
        before = self.rules()
        r = self.run_t("protocol-del", "rule=ZZ MADE RULE ONE")
        self.assertEqual(r.stdout, "deleted protocol rule: ZZ MADE RULE ONE\n")
        after = self.rules()
        self.assertEqual(after, [x for x in before if str(x[0]).strip().upper() != "ZZ MADE RULE ONE"])
        self.assertEqual(len(after), len(before) - 1)
        self.assertIn("Zz Made Rule Two", [x[0] for x in after])

    def test_protocol_del_of_a_rule_not_there_or_of_no_rule_says_so_in_one_plain_line_and_writes_nothing(self):
        """Found in session 1 of T27, 12 Nov: with no rule it said no protocol rule named None."""
        test_rows.protocol(self.xlsx, ["Zz Made Rule One"])
        before = sha(self.xlsx)
        needs = 'protocol-del needs rule="...", the name of the rule to remove'
        for args, said in ((("rule=Zz No Such Rule",), "no protocol rule named Zz No Such Rule"),
                           ((), needs), (("rule=",), needs), (("rule=   ",), needs)):
            with self.subTest(args=args):
                r = self.run_t("protocol-del", *args, ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual((r.stdout, r.stderr), ("", said + "\n"))
                for word in ("Traceback", "None"):
                    self.assertNotIn(word, r.stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])


class HistoryScanTests(TrackerCase):
    """history-scan, the index of every resume file, for "did we apply there before?". A file counts when it is a pdf,
    docx or tex whose name holds resume or cv as a word of its own and the owner's name, [owner] name of
    config/me.toml, read as the scan runs. With no name there, every such file counts. A file links to the role whose
    build_slug its name gives, between the owner's name and the word. Each test reads a folder of its own, never his
    Downloads, and a me.toml of its own with a made-up owner, so it reads the same in his folder and in a kit."""

    def setUp(self):
        super().setUp()
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.files = self.home / "Downloads"
        self.files.mkdir()
        self.me = self.owned_by(OWNER)

    def owned_by(self, name, file="me.toml"):
        """A me.toml of the test's own, beside its Downloads, with name as [owner] name. Returns its path."""
        p = self.home / file
        p.write_text(f"[owner]\nname = {json.dumps(name)}\n", encoding="utf-8")
        return p

    def scan(self, *args):
        """history-scan on the copy, in this process, with the owner of the test's own me.toml and its own home folder,
        since the tracker reads the owner from its own folder. Returns what it printed."""
        out = io.StringIO()
        with mock.patch.object(tracker, "XLSX", self.xlsx), mock.patch.object(tracker, "LOCK", self.xlsx.with_name(self.xlsx.name + ".lock")), \
                mock.patch.object(tracker, "ME", self.me), mock.patch.object(Path, "home", return_value=self.home), \
                contextlib.redirect_stdout(out):
            try:
                tracker.cmd_history_scan(list(args))
            finally:
                tracker.unlock()
        return out.getvalue()

    def put(self, name, day="2026-10-05", folder=None):
        f = (folder or self.files) / name
        f.write_text("Made for a test.", encoding="utf-8")
        at = dt.datetime.fromisoformat(f"{day}T12:00:00").timestamp()  # noon on this machine's clock, which the scan reads its day by
        os.utime(f, (at, at))
        return f

    def history(self):
        return [tuple(d.get(k) for k in tracker.HISTORY_COLS) for d in self.records("History")]

    def cv_files(self, ids):
        return [self.record(i)[1].get("cv_file") for i in ids]

    def generic(self, kind):
        """(the id of the role whose build_slug reads generic, or None, and 1 when a file of that kind with no role in
        its name links to it). A file with no role reads as (generic), so it links to such a role of the copy."""
        rows = {tracker.norm(d.get("build_slug")).replace(" ", ""): d for d in self.records("Pipeline") if d.get("build_slug")}
        d = rows.get("generic")
        if d is None:
            return None, 0
        cv = str(d.get("cv_file") or "")
        return d["id"], int(not cv or (cv.endswith(".docx") and kind == "pdf"))

    def test_each_resume_file_is_indexed_once_and_linked_to_the_role_its_name_gives(self):
        # made rows, since three need no CV file, and no command empties the link a row of the copy may hold there
        ids = [test_rows.made(self.xlsx, build_slug=slug, **cv)[0]["id"] for slug, cv in (
            ("ZzMadeSlugOne", {}), ("ZzMadeSlugTwo", {}), ("ZzMadeSlugThree", {}),
            ("ZzMadeSlugFour", {"cv_file": "cv/zz_made_four.docx"}), ("ZzMadeSlugFive", {"cv_file": "cv/zz_made_five.pdf"}))]
        one = self.put("Ada_Lovelace_ZzMadeSlugOne_CV.pdf")  # an underscore is a word character, so \b never reads this CV
        two = self.put("Ada-Lovelace-ZzMadeSlugTwo-Resume.docx")
        three = self.put("Ada Lovelace ZzMadeSlugThree CV.tex")
        four = self.put("AdaLovelace_ZzMadeSlugFour_cv.pdf")  # a pdf takes the place of a docx, and the name may run on
        five = self.put("Ada_Love-lace_ZzMadeSlugFive_Resume.docx")  # a docx never takes the place of a pdf, and a split name reads
        plain = self.put("ada-lovelace-cv.tex", day="2026-09-30")  # no role in its name
        for name in ("Someone_Else_Resume.pdf", "Ada_Lovelace_Notes.pdf", "Ada_Lovelace_ZzMadeSlugOne_CV.txt", "cvs_receipt.pdf",
                     "Ada_Lovelace_cvs_receipt.pdf"):
            self.put(name)  # another's file, no resume or cv in the name, a kind of file it never reads, and cv inside a word
        (self.files / "Ada_Lovelace_ZzMadeSlugOne_Folder_CV.pdf").mkdir()  # a folder is no file
        generic, extra = self.generic("tex")
        want = {one: ("2026-10-05", "ZzMadeSlugOne", one.name, "pdf", str(one), ids[0]),
                two: ("2026-10-05", "ZzMadeSlugTwo", two.name, "docx", str(two), ids[1]),
                three: ("2026-10-05", "ZzMadeSlugThree", three.name, "tex", str(three), ids[2]),
                four: ("2026-10-05", "ZzMadeSlugFour", four.name, "pdf", str(four), ids[3]),
                five: ("2026-10-05", "ZzMadeSlugFive", five.name, "docx", str(five), ids[4]),
                plain: ("2026-09-30", "(generic)", plain.name, "tex", str(plain), generic)}
        before = self.history()
        said = self.scan(str(self.files))
        self.assertEqual(said, f"history: 6 new files indexed from {self.files}, {4 + extra} Pipeline rows linked to their resume\n")
        indexed = before + [want[f] for f in sorted(want)]
        self.assertEqual(self.history(), indexed)
        linked = [str(one), str(two), str(three), str(four), "cv/zz_made_five.pdf"]
        self.assertEqual(self.cv_files(ids), linked)
        again = self.scan(str(self.files))
        self.assertEqual(again, f"history: 0 new files indexed from {self.files}, 0 Pipeline rows linked to their resume\n")
        self.assertEqual(self.history(), indexed)
        self.assertEqual(self.cv_files(ids), linked)
        self.assertEqual(self.leftovers(), [])

    def test_his_own_files_still_link_with_his_name(self):
        """His name, as his config/me.toml holds it, on a me.toml of the test's own. A file may split his last name."""
        self.me = self.owned_by(HIS)
        first, last = HIS.split()[0], HIS.split()[-1]
        ids = [test_rows.made(self.xlsx, build_slug=slug)[0]["id"] for slug in ("ZzMadeSlugHis", "ZzMadeSlugSplit")]
        his = self.put(f"{first}_{last}_ZzMadeSlugHis_Resume.pdf")
        split = self.put(f"{first} {last[:2]}-{last[2:].capitalize()} ZzMadeSlugSplit CV.pdf")
        self.put("Ada_Lovelace_ZzMadeSlugHis_CV.pdf")  # a file of another owner
        before = self.history()
        self.assertEqual(self.scan(str(self.files)), f"history: 2 new files indexed from {self.files}, 2 Pipeline rows linked to their resume\n")
        self.assertEqual(self.history(), before + sorted([("2026-10-05", "ZzMadeSlugHis", his.name, "pdf", str(his), ids[0]),
                                                          ("2026-10-05", "ZzMadeSlugSplit", split.name, "pdf", str(split), ids[1])],
                                                         key=lambda t: Path(t[4])))  # in the order the scan reads its folder
        self.assertEqual(self.cv_files(ids), [str(his), str(split)])

    def test_with_no_owner_name_every_resume_file_counts_and_its_role_comes_before_the_word(self):
        """A starter kit names no owner until its setup runs, and a me.toml that is not there or does not read names
        none either. cv inside another word is still no CV."""
        broken = self.home / "broken.toml"
        broken.write_text("[owner\nname = ", encoding="utf-8")
        for n, me in enumerate((self.owned_by("", "empty.toml"), self.home / "not-there.toml", broken)):
            with self.subTest(me=me.name):
                self.me = me
                folder = self.files / f"case{n}"
                folder.mkdir()
                rid = test_rows.made(self.xlsx, build_slug=f"ZzMadeSlugNone{n}")[0]["id"]
                mine = self.put(f"ZzMadeSlugNone{n}_CV.pdf", folder=folder)
                named = self.put(f"Ada_Lovelace_ZzMadeSlugNone{n}_Resume.docx", folder=folder)  # no name to strip, so it stays
                self.put("cvs_receipt.pdf", folder=folder)
                self.put("Notes.pdf", folder=folder)
                before = self.history()
                self.assertEqual(self.scan(str(folder)), f"history: 2 new files indexed from {folder}, 1 Pipeline rows linked to their resume\n")
                self.assertEqual(self.history(), before + [
                    ("2026-10-05", f"Ada_Lovelace_ZzMadeSlugNone{n}", named.name, "docx", str(named), None),
                    ("2026-10-05", f"ZzMadeSlugNone{n}", mine.name, "pdf", str(mine), rid)])
                self.assertEqual(self.cv_files([rid]), [str(mine)])

    def test_a_name_with_marks_reads_in_a_file_name_written_either_way(self):
        """A Mac may hand a file name back with each accent as a mark of its own, after its letter. The owner's name in
        config/me.toml is written with the accent in the letter. Both read as the same name."""
        self.me = self.owned_by("José Núñez")
        rid = test_rows.made(self.xlsx, build_slug="ZzMadeSlugMarks")[0]["id"]
        f = self.put("José_Núñez_ZzMadeSlugMarks_CV.pdf")
        self.assertEqual(self.scan(str(self.files)), f"history: 1 new files indexed from {self.files}, 1 Pipeline rows linked to their resume\n")
        self.assertEqual(self.history()[-1][1:], ("ZzMadeSlugMarks", f.name, "pdf", str(f), rid))

    def test_with_no_folder_it_reads_downloads_in_the_home_folder_and_makes_the_sheet_an_old_workbook_lacks(self):
        wb = self.wb()
        if "History" in wb.sheetnames:  # a workbook from before the sheet came has none
            wb.remove(wb["History"])
            wb.save(self.xlsx)
        f = self.put("Ada_Lovelace_ZzMadeSlugHome_CV.pdf")
        self.assertEqual(self.scan(), f"history: 1 new files indexed from {self.files}, 0 Pipeline rows linked to their resume\n")
        wb = self.wb()
        self.assertEqual(wb.sheetnames.index("History"), wb.sheetnames.index("Protocol") + 1)
        self.assertEqual(tracker.cols_for(wb["History"]), tracker.HISTORY_COLS)
        self.assertEqual(self.history(), [("2026-10-05", "ZzMadeSlugHome", f.name, "pdf", str(f), None)])

    def test_a_folder_that_is_not_there_stops_with_one_plain_line_before_anything_is_written(self):
        """Found in session 1 of T27, 12 Nov: a folder that is not there ended in a Python traceback."""
        file = self.put("Ada_Lovelace_ZzMadeSlugFile_CV.pdf")  # a file where the folder should be is no folder either
        before = sha(self.xlsx)
        for missing in (self.files / "not-there", file):
            with self.subTest(missing=missing.name):
                r = self.run_t("history-scan", str(missing), ok=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual((r.stdout, r.stderr), ("", f"There is no folder at {missing}, so nothing changed.\n"))
                for word in ("Traceback", "None"):
                    self.assertNotIn(word, r.stderr)
        self.assertEqual(sha(self.xlsx), before)
        self.assertEqual(self.leftovers(), [])

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "a folder no one may read stops only a user who is not root")
    def test_a_folder_it_may_not_read_stops_with_one_plain_line_before_anything_is_written(self):
        shut = self.files / "shut"
        shut.mkdir()
        shut.chmod(0)
        self.addCleanup(shut.chmod, 0o755)
        before = sha(self.xlsx)
        r = self.run_t("history-scan", str(shut), ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((r.stdout, r.stderr), ("", f"The folder at {shut} could not be read, so nothing changed.\n"))
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(sha(self.xlsx), before)


if __name__ == "__main__":
    unittest.main()
