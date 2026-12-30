import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app


class DropClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_kills_codex_process(self):
        proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "import time; time.sleep(60)")
        app.clients["scripter"] = proc
        await app.drop_client("scripter")
        self.assertNotIn("scripter", app.clients)
        self.assertIsNotNone(proc.returncode)

    async def test_interrupts_and_disconnects_claude(self):
        c = AsyncMock()
        app.clients["scripter"] = c
        await app.drop_client("scripter")
        c.interrupt.assert_awaited()
        c.disconnect.assert_awaited()
        self.assertNotIn("scripter", app.clients)

    async def test_never_raises(self):
        c = AsyncMock()
        c.disconnect.side_effect = RuntimeError("boom")
        app.clients["scripter"] = c
        await app.drop_client("scripter")
        await app.drop_client("nobody")


class CodexTimeoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_hung_codex_times_out_and_is_killed(self):
        hang = [sys.executable, "-c", "import sys,time; sys.stderr.write('x'*200000); sys.stderr.flush(); time.sleep(60)"]
        with patch.object(app, "codex_bin", return_value="codex"), patch.object(app, "codex_args", return_value=hang), \
                patch.object(app, "kb_snapshot", lambda *a: None), patch.dict(app.CONFIG, {"job_timeout_s": 1}):
            with self.assertRaises(RuntimeError) as cm:
                await app.run_codex("scripter", "hi", 0)
        self.assertIn("Timed out", str(cm.exception))
        self.assertNotIn("scripter", app.clients)


if __name__ == "__main__":
    unittest.main()


class PlanRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_crash_blocks_plan_with_reason(self):
        plan = {"status": "running", "tasks": []}
        with patch.multiple(app, plan=plan, save_plan=lambda: None, push_plan=AsyncMock(), emit=AsyncMock()), \
                patch.object(app, "_run_plan", AsyncMock(side_effect=KeyError("phase"))):
            await app.run_plan()
        self.assertEqual(plan["status"], "blocked")
        self.assertIn("KeyError", plan["blocked"][0]["reason"])

    async def test_start_plan_only_once(self):
        gate = asyncio.Event()
        with patch.object(app, "_run_plan", AsyncMock(side_effect=lambda r: gate.wait())) as rp:
            t1 = app.start_plan()
            t2 = app.start_plan(resume=True)
            self.assertIs(t1, t2)
            gate.set()
            await t1
        self.assertEqual(rp.await_count, 1)


class AutopilotCapTests(unittest.IsolatedAsyncioTestCase):
    async def test_cap_turns_autopilot_off(self):
        prefs = {"autopilot": True, "autopilot_max_runs": 2}
        with patch.multiple(app, prefs=prefs, emit=AsyncMock()), patch.object(app, "PREFS_FILE", Path(self.tmp) / "p.json"), \
                patch.dict(app.autopilot_runs, {"day": "", "n": 0}):
            self.assertTrue(await app.autopilot_budget_ok())
            self.assertTrue(await app.autopilot_budget_ok())
            self.assertFalse(await app.autopilot_budget_ok())
        self.assertFalse(prefs["autopilot"])

    async def test_reblocked_task_resent_at_most_twice(self):
        it = {"id": "T1", "owner": "scripter", "title": "x", "status": "blocked", "note": ""}
        board = [it]
        with patch.multiple(app, prefs={"autopilot": True}, board=board, preview_list=lambda: []), \
                patch.object(app, "autopilot_sent", set()), patch.object(app, "autopilot_tries", {}), \
                patch.dict(app.autopilot_runs, {"day": "", "n": 0}), \
                patch.object(app, "run_agent", new_callable=AsyncMock) as run:
            for _ in range(4):
                await app.autopilot_tick()
                it["status"] = "todo"
                await app.autopilot_tick()
                it["status"] = "blocked"
            await asyncio.sleep(0)
        self.assertEqual(run.await_count, 2)

    def setUp(self):
        import tempfile
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = d.name


class QuickJobsTests(unittest.TestCase):
    def test_overlapping_quick_jobs(self):
        app.quick_on("modeler")
        app.quick_on("modeler")
        app.quick_off("modeler")
        self.assertTrue(app.text_is_quick("modeler"))
        app.quick_off("modeler")
        self.assertFalse(app.text_is_quick("modeler"))


class LaneTests(unittest.TestCase):
    def test_file_and_folder_entries(self):
        lane = ["src/server/services/MonetizationService.luau", "vault/"]
        self.assertTrue(app.in_lane("src/server/services/MonetizationService.luau", lane))
        self.assertFalse(app.in_lane("src/server/services/MonetizationService.luau.bak", lane))
        self.assertFalse(app.in_lane("src/server/services/CoinService.luau", lane))
        self.assertTrue(app.in_lane("vault/decisions.md", lane))
        self.assertTrue(app.in_lane("vault", lane))

    def test_narrowed_lanes(self):
        self.assertFalse(app.out_of_lane("economy", app.WORKSPACE / "src/shared/config/Economy.luau"))
        self.assertTrue(app.out_of_lane("economy", app.WORKSPACE / "src/shared/config/Products.luau"))
        self.assertTrue(app.out_of_lane("security", app.WORKSPACE / "src/server/services/CoinService.luau"))
        self.assertFalse(app.out_of_lane("artist", app.WORKSPACE / "installers/Sword.lua"))
