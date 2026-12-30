"""Training the helpers: 👍/👎 ratings, learning from your own game updates, and the agent exam."""
import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import exam
import gamestats
import improve
import knowledge


class RatingStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = improve.Ratings(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_rate_apply_and_down_votes_become_lessons(self):
        rec = {"id": "J1", "agent": "ui", "task": "make a shop", "status": "ok", "ended": time.time()}
        self.r.keep_result(rec, "Built the shop panel.")
        self.assertEqual(self.r.result("J1")["text"], "Built the shop panel.")
        self.r.rate("J1", -1, "buttons too small on phone", "Neo")
        runs = self.r.apply([dict(rec), {"id": "J2", "agent": "ui", "status": "ok"}])
        self.assertEqual(runs[0]["rating"], -1)
        self.assertNotIn("rating", runs[1])
        issues = improve.find_issues(runs)
        bad = [i for i in issues if i["kind"] == "rated_down"]
        self.assertEqual(len(bad), 1)
        self.assertIn("buttons too small", bad[0]["evidence"])
        self.assertEqual(improve.measure(runs)["ui"]["down"], 1)
        with self.assertRaises(ValueError):
            self.r.rate("J1", 5)

    def test_only_recent_results_are_kept(self):
        with patch.object(improve.Ratings, "KEEP_RESULTS", 3):
            for i in range(5):
                self.r.keep_result({"id": f"J{i}", "agent": "ui", "ended": i}, "x")
            self.assertIsNone(self.r.result("J0"))
            self.assertIsNotNone(self.r.result("J4"))


class RateRunAppTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.kb = knowledge.Library(Path(self.tmp.name) / "k")
        self.ratings = improve.Ratings(Path(self.tmp.name) / "runs")
        self.hist = {"scripter": [{"role": "rate", "run": "J9"}]}
        for p in (patch.object(app, "KB", self.kb), patch.object(app, "RATINGS", self.ratings), patch.object(app, "history", self.hist),
                  patch.object(app, "emit", AsyncMock())):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.kb.db.close)
        self.ratings.keep_result({"id": "J9", "agent": "scripter", "task": "add a lava brick", "status": "ok", "tools": 4,
                                  "cost": .05, "game": "main", "ended": time.time()}, "Lava part kills on touch; ForceField 3 s.")

    async def test_thumbs_up_saves_a_good_example_for_that_helper(self):
        msg = await app.rate_run("J9", 1, "", "Neo")
        self.assertIn("good example", msg)
        hits = [e for e in self.kb.search("good example lava", limit=5) if "Good example" in e["title"]]
        self.assertEqual(len(hits), 1)
        full = self.kb.get(hits[0]["id"])
        self.assertEqual((full["kind"], full["scope_agent"], full["category"]), ("lesson", "scripter", "architecture"))
        self.assertIn("ForceField", full["body"])
        self.assertEqual(self.hist["scripter"][0]["rated"], 1)

    async def test_thumbs_down_is_recorded_and_unknown_runs_refused(self):
        msg = await app.rate_run("J9", -1, "kills on spawn too", "Neo")
        self.assertIn("self-improvement", msg)
        self.assertEqual(self.ratings.all()["J9"]["note"], "kills on spawn too")
        self.assertIn("too old", await app.rate_run("nope", 1, "", "Neo"))
        self.assertIn("Pick", await app.rate_run("J9", 0, "", "Neo"))

    def test_only_real_work_gets_rating_buttons(self):
        self.assertTrue(app.rateable({"agent": "ui", "status": "ok"}, "user"))
        self.assertFalse(app.rateable({"agent": "bugtester", "status": "ok"}, "acceptance"))
        self.assertFalse(app.rateable({"agent": "ui", "status": "ok"}, "improve"))


def series(at, before, after, days=9):
    return {gamestats.day(at + k * 86400): (before if k < 0 else after) for k in range(-days, days)}


class UpdateImpactTests(unittest.TestCase):
    def test_week_before_vs_week_after(self):
        now = time.time()
        at = now - 10 * 86400
        d = {"analytics": {"ForwardD1Retention": series(at, 20, 24), "DailyActiveUsers": series(at, 1000, 1010)}, "public": []}
        self.assertIsNone(gamestats.update_impact(d, {"at": now - 3 * 86400, "text": "too soon"}, now))
        i = gamestats.update_impact(d, {"at": at, "text": "Plan finished: shop"}, now)
        d1 = next(r for r in i["rows"] if r["metric"] == "ForwardD1Retention")
        self.assertEqual((d1["before"], d1["after"], d1["change_pct"]), (20, 24, 20.0))
        self.assertEqual(i["headline"], "Day-1 retention +20.0%")          # +1% players is noise, not a headline
        page = gamestats.impact_page(i)
        self.assertIn("+4.0 pts", page["body"])
        self.assertIn("one data point", page["body"])

    def test_without_an_analytics_key_uses_visits(self):
        now = time.time()
        at = now - 9 * 86400
        pub = [{"at": at + k * 86400, "visits": 1000 * (k + 20) if k < 0 else 19000 + 2000 * k} for k in range(-8, 9)]
        i = gamestats.update_impact({"analytics": {}, "public": pub}, {"at": at, "text": "x"}, now)
        self.assertEqual(i["rows"][0]["metric"], "VisitsPerDay")
        self.assertGreater(i["rows"][0]["change_pct"], 50)

    def test_app_writes_each_update_result_once(self):
        with tempfile.TemporaryDirectory() as tmpd:
            kb = knowledge.Library(Path(tmpd) / "k")
            store = gamestats.Store(Path(tmpd) / "s")
            at = time.time() - 10 * 86400
            data = {"universe_id": 42, "analytics": {"ForwardD1Retention": series(at, 20, 24)}, "public": [],
                    "markers": [{"at": at, "text": "Plan finished: pets"}, {"at": time.time() - 86400, "text": "too new"}]}
            with patch.object(app, "KB", kb), patch.object(app, "STATS", store), \
                    patch.object(app, "read_games", lambda: {"games": [{"slug": "main", "name": "Pet Park"}]}):
                self.assertEqual(app.learn_from_updates("main", data), 1)
                self.assertEqual(app.learn_from_updates("main", store.load(42)), 0)
            pages = [e for e in kb.search("update result pets", limit=5, game="main") if e["title"].startswith("Update result")]
            self.assertEqual(len(pages), 1)
            self.assertEqual(kb.get(pages[0]["id"], game="main")["status"], "observed")
            kb.db.close()


class ExamUnitTests(unittest.TestCase):
    def test_shipped_exam_is_valid(self):
        import agents
        tasks = exam.load_tasks(app.EXAM_FILE, set(agents.AGENTS))
        self.assertEqual(len(tasks), 20)
        self.assertEqual(len(exam.pick(tasks, "quick")), 6)
        self.assertTrue(all(2 <= len(t["done_when"]) <= 4 for t in tasks))

    def test_bad_exam_files_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "e.json"
            p.write_text(json.dumps({"tasks": [{"id": "a", "agent": "ui", "title": "t", "task": "x", "done_when": ["y"]}] * 2}))
            with self.assertRaises(exam.ExamError):
                exam.load_tasks(p)
            p.write_text(json.dumps({"tasks": [{"id": "a", "agent": "wizard", "title": "t", "task": "x", "done_when": ["y"]}]}))
            with self.assertRaises(exam.ExamError):
                exam.load_tasks(p, {"ui"})

    def test_scoring(self):
        self.assertEqual(exam.score({"outcome": "passed", "rounds": 0}), ("passed", 100))
        self.assertEqual(exam.score({"outcome": "passed", "rounds": 2}), ("passed", 60))
        self.assertEqual(exam.score({"outcome": "unverified"}), ("unverified", None))
        self.assertEqual(exam.score({"outcome": "failed", "accept": {"verified": True, "passed": 1, "total": 2}}), ("failed", 20))
        self.assertEqual(exam.score({"outcome": "failed"}), ("failed", 0))
        s = exam.summarize([{"status": "passed", "points": 100, "rounds": 0, "cost": .1, "secs": 60},
                            {"status": "unverified", "points": None, "cost": .2, "secs": 60}])
        self.assertEqual((s["score"], s["graded"], s["passed"], s["first_try"]), (100, 1, 1, 1))

    def test_compare_with_the_previous_exam(self):
        with tempfile.TemporaryDirectory() as d:
            st = exam.Store(Path(d))
            old = {"id": "exam-1", "which": "quick", "started": 1, "status": "finished", "setup": {"learned_rules": "a"},
                   "results": [{"id": "x", "title": "X", "points": 60}], "summary": exam.summarize([{"status": "passed", "points": 60}])}
            st.save(old)
            cur = {"id": "exam-2", "which": "quick", "started": 2, "status": "finished", "setup": {"learned_rules": "b"},
                   "results": [{"id": "x", "title": "X", "points": 100}], "summary": exam.summarize([{"status": "passed", "points": 100}])}
            c = exam.compare(cur, st.last("quick", before=2))
            self.assertEqual((c["verdict"], c["score_change"], c["changed_setup"]), ("better", 40, ["learned_rules"]))
            self.assertEqual(c["tasks"][0]["after"], 100)
            self.assertIsNone(st.last("full"))


class ExamAppTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for p in (patch.object(app, "EXAMS", exam.Store(Path(self.tmp.name))), patch.object(app, "emit", AsyncMock()),
                  patch.object(app, "push_board", AsyncMock()), patch.dict(app.exam_state, {"status": "idle", "run": None, "current": ""})):
            p.start()
            self.addCleanup(p.stop)

    def test_exam_never_runs_outside_its_own_game(self):
        with patch.object(app, "exam_game", lambda: {"slug": "agent-exam"}), patch.object(app, "active_game", lambda: "main"):
            self.assertIn("own game", app.exam_blocker())
        with patch.object(app, "exam_game", lambda: None):
            self.assertIn("own game", app.exam_blocker())

    async def test_reset_refuses_in_a_real_game(self):
        with patch.object(app, "exam_game", lambda: {"slug": "agent-exam"}), patch.object(app, "active_game", lambda: "main"):
            with self.assertRaises(RuntimeError):
                await app.exam_reset()

    async def test_a_quick_exam_runs_every_task_and_grades_it(self):
        outcomes = iter([{"outcome": "passed", "rounds": 0}, {"outcome": "passed", "rounds": 1}, {"outcome": "failed"},
                         {"outcome": "passed", "rounds": 0}, {"outcome": "unverified"}, {"outcome": "passed", "rounds": 0}])
        seen = []

        async def fake_task(t, item, ctx, report=None, stop=None):
            seen.append((t["agent"], ctx))
            report.update(next(outcomes))
        board = []
        with patch.object(app, "run_checked_task", fake_task), patch.object(app, "exam_reset", AsyncMock()), \
                patch.object(app, "board", board), patch.object(app, "save_board", lambda: None):
            await app.exam_run("quick", "Neo")
        runs = app.EXAMS.all()
        self.assertEqual(len(runs), 1)
        r = runs[0]
        self.assertEqual((r["status"], r["summary"]["tasks"], r["summary"]["passed"], r["summary"]["graded"]), ("finished", 6, 4, 5))
        self.assertEqual(r["summary"]["score"], round((100 + 80 + 0 + 100 + 100) / 5, 1))
        self.assertIn("[Agent exam", seen[0][1])
        self.assertIn("Done when", seen[0][1])
        self.assertEqual(app.exam_state["status"], "idle")


class CheckedTaskReportTests(unittest.IsolatedAsyncioTestCase):
    async def test_report_counts_fix_rounds_and_verification(self):
        item = app.board_add("x", "ui", "exam")
        self.addCleanup(lambda: app.board.remove(item) if item in app.board else None)
        states = iter([("blocked", "Quality checks blocked completion: x"), ("done", "")])

        async def run(aid, text, source="user", task_id=None, depth=0):
            s, n = next(states)
            app.board_set(task_id, s, n)

        async def accept(t, it):
            t["_accept"] = {"verified": True, "total": 2, "passed": 2, "errors": 0}
            return True, ""
        rep = {}
        with patch.object(app, "run_agent", run), patch.object(app, "acceptance_check", accept), \
                patch.object(app, "push_board", AsyncMock()), patch.object(app, "plan", None), patch.object(app, "log", lambda *a, **k: None):
            await app.run_checked_task({"agent": "ui", "task": "x", "done_when": ["a", "b"]}, item, "ctx", report=rep)
        self.assertEqual((rep["outcome"], rep["rounds"], rep["gate_blocks"]), ("passed", 1, 1))


if __name__ == "__main__":
    unittest.main()
