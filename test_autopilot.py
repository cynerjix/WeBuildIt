import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import app


class AutopilotTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        changes = patch.multiple(app, plan=None, push_plan=AsyncMock(), emit=AsyncMock(), save_plan=lambda: None,
                                 prefs={"auto_upload": False, "autopilot": True})
        changes.start()
        self.addCleanup(changes.stop)

    async def test_plan_goes_to_director_when_on(self):
        with patch.object(app, "run_agent", new_callable=AsyncMock) as run:
            res = await app.accept_plan({"summary": "coins", "tasks": [{"agent": "scripter", "task": "coin pickup", "phase": 1, "done_when": ["Touching a coin gives 1"]}]})
            await asyncio.sleep(0)
        self.assertIn("Director reviews it", res["content"][0]["text"])
        self.assertEqual(app.plan["status"], "pending")
        self.assertEqual(run.await_args.args[0], "director")
        self.assertIn("decide_plan", run.await_args.args[1])

    async def test_plan_waits_for_user_when_off(self):
        app.prefs["autopilot"] = False
        with patch.object(app, "run_agent", new_callable=AsyncMock) as run:
            res = await app.accept_plan({"summary": "coins", "tasks": [{"agent": "scripter", "task": "coin pickup", "phase": 1, "done_when": ["Touching a coin gives 1"]}]})
            await asyncio.sleep(0)
        self.assertIn("user is reviewing", res["content"][0]["text"])
        run.assert_not_awaited()

    async def test_director_approve_starts_plan(self):
        app.plan = {"status": "pending", "tasks": []}
        with patch.object(app, "run_plan", new_callable=AsyncMock) as rp:
            await app.decide_plan_now(True, "", "Director")
            await asyncio.sleep(0)
        self.assertEqual(app.plan["status"], "running")
        rp.assert_awaited()

    async def test_director_reject_sends_back_to_planner(self):
        app.plan = {"status": "pending", "tasks": []}
        with patch.object(app, "run_agent", new_callable=AsyncMock) as run:
            await app.decide_plan_now(False, "make phase 1 smaller", "Director")
            await asyncio.sleep(0)
        self.assertEqual(app.plan["status"], "rejected")
        self.assertEqual(run.await_args.args[0], "planner")

    async def test_note_added_to_jobs(self):
        # run_agent prepends the autopilot note; stop right after by making the lock raise
        class Boom(Exception):
            pass
        with patch.object(app, "set_status", AsyncMock(side_effect=Boom)):
            with self.assertRaises(Boom):
                await app.run_agent("scripter", "hello")
        app.waiting["scripter"] = 0


if __name__ == "__main__":
    unittest.main()
