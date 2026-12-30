import unittest
from unittest.mock import AsyncMock, patch

import app


class TeamTalkTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        changes = patch.multiple(app, emit=AsyncMock(), log=lambda *a: None, asking={})
        changes.start()
        self.addCleanup(changes.stop)

    async def test_gets_answer_back(self):
        with patch.object(app, "run_agent", AsyncMock(return_value="models/anims/Punch.fbx")) as run:
            out = await app.ask_teammate_now("vfx", "cinematic", "where's the punch camera file?")
        self.assertIn("models/anims/Punch.fbx", out)
        self.assertEqual(run.await_args.args[0], "cinematic")
        self.assertEqual(app.asking, {})

    async def test_no_waiting_loop(self):
        app.asking["cinematic"] = "vfx"        # cinematic is already waiting on vfx
        with patch.object(app, "run_agent", AsyncMock()) as run:
            out = await app.ask_teammate_now("vfx", "cinematic", "?")
        self.assertIn("waiting on you", out)
        run.assert_not_awaited()

    async def test_unknown_or_self(self):
        self.assertIn("unknown", await app.ask_teammate_now("vfx", "vfx", "?"))
        self.assertIn("unknown", await app.ask_teammate_now("vfx", "nobody", "?"))

    async def test_no_answer_falls_back(self):
        with patch.object(app, "run_agent", AsyncMock(return_value="")):
            out = await app.ask_teammate_now("vfx", "cinematic", "?")
        self.assertIn("assign_task", out)


class AskUserTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        changes = patch.multiple(app, emit=AsyncMock(), questions=[], VAULT=Path(tmp.name),
                                 prefs={"auto_upload": False, "autopilot": False})
        changes.start()
        self.addCleanup(changes.stop)

    async def test_needs_options(self):
        out = await app.ask_user_now("ui", "Which color?", ["red"])
        self.assertIn("2 to 4", out)
        self.assertEqual(app.questions, [])

    async def test_question_waits_for_click_then_reaches_helper(self):
        out = await app.ask_user_now("ui", "Which color?", ["red", "blue", "green", "pink", "extra"])
        self.assertIn("one click", out)
        q = app.questions[0]
        self.assertEqual(q["options"], ["red", "blue", "green", "pink"])
        with patch.object(app, "run_agent", AsyncMock()) as run:
            await app.answer_question(q, "blue", "Neo")
            import asyncio
            await asyncio.sleep(0)
        self.assertEqual(q["status"], "answered")
        self.assertEqual(run.await_args.args[0], "ui")
        self.assertIn("Answer: blue", run.await_args.args[1])

    async def test_self_decide_questions_bounce_back(self):
        for q in ["Should I do that edit to the shot parts, or do you want to hand it to the Cinematic Builder?",
                  "Do you want me to rebuild the punch?", "Which approach do you prefer?"]:
            out = await app.ask_user_now("vfx", q, ["Yes", "No"])
            self.assertIn("your call", out, q)
        self.assertEqual(app.questions, [])

    async def test_big_calls_still_reach_user(self):
        out = await app.ask_user_now("gamepass", "Should I price the VIP pass at 199 or 299 Robux?", ["199", "299"])
        self.assertIn("one click", out)

    async def test_autopilot_director_picks(self):
        app.prefs["autopilot"] = True
        with patch.object(app, "ask", AsyncMock(return_value="Blue.")), patch.object(app, "run_agent", AsyncMock()):
            out = await app.ask_user_now("ui", "Which color?", ["Red", "Blue"])
        self.assertIn("Blue", out)
        self.assertEqual(app.questions[0]["answer"], "Blue")


class StudioGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_studio_helper_waits_then_goes(self):
        answers = iter([False, False, True])
        gate = {"ok": None, "reason": "Open your place", "checked": 0.0, "skip_until": 0.0, "waiting": []}
        with patch.multiple(app, studio_gate=gate, studio_server=lambda: {"command": "x"}, emit=AsyncMock(),
                            set_status=AsyncMock(), studio_check=AsyncMock(side_effect=lambda *a, **k: next(answers))), \
                patch("asyncio.sleep", AsyncMock()):
            await app.wait_for_studio("modeler")
            self.assertEqual(gate["waiting"], [])
            self.assertEqual(app.studio_check.await_count, 3)

    async def test_non_studio_and_quick_jobs_skip(self):
        with patch.multiple(app, studio_server=lambda: {"command": "x"}, studio_check=AsyncMock(return_value=False)):
            await app.wait_for_studio("planner")        # read-only helper
            await app.wait_for_studio("director")
            app.quick_on("modeler")
            try:
                await app.wait_for_studio("modeler")    # answering a teammate's quick question
            finally:
                app.quick_off("modeler")
            app.studio_check.assert_not_awaited()


class DirectChatTests(unittest.TestCase):
    def test_team_note_lists_open_work(self):
        board = [{"id": "T1", "owner": "cinematic", "status": "doing", "title": "Punch scene camera"},
                 {"id": "T2", "owner": "vfx", "status": "done", "title": "old"}]
        with patch.object(app, "board", board):
            note = app.team_note("vfx", "Neo")
        self.assertIn("Punch scene camera", note)
        self.assertNotIn("old", note)
        self.assertIn("ask_teammate", note)


class WakeTests(unittest.TestCase):
    def test_wake_code_present_in_both_engines(self):
        src = open(app.__file__).read()
        self.assertEqual(src.count("finished task {task_id} you gave them"), 2)


if __name__ == "__main__":
    unittest.main()
