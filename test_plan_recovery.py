import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from zipfile import ZipFile

import app


class PlanRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        src = self.root / "src"
        src.mkdir()
        (src / "main.luau").write_text("original")
        self.plan = {"status": "running", "phase": 1, "tasks": [
            {"phase": 1, "agent": "planner", "task": "work", "board": "old"}]}
        changes = patch.multiple(app, ROOT=self.root, WORKSPACE=self.root, plan=self.plan,
                                 board=[], push_plan=AsyncMock(), push_board=AsyncMock(),
                                 emit=AsyncMock(), log=lambda *args: None)
        changes.start()
        self.addCleanup(changes.stop)

    async def test_stop_in_final_phase_keeps_original_save(self):
        (self.root / "saved.rbxl").write_bytes(b"saved place")
        async def worker(*args, **kwargs):
            (self.root / "src/main.luau").write_text("changed")
            self.plan["status"] = "stopping"
        with patch.object(app, "run_agent", side_effect=worker) as run:
            await app.run_plan()
            self.assertEqual(run.await_count, 1)
        self.assertEqual(self.plan["status"], "stopped")
        path = self.root / "checkpoints" / (self.plan["checkpoints"]["1"] + ".zip")
        app.save_checkpoint(self.root, path)
        with ZipFile(path) as z:
            self.assertEqual(z.read("src/main.luau"), b"original")
            self.assertEqual(z.read("saved.rbxl"), b"saved place")

    async def test_resume_dispatches_plan_task_once(self):
        self.plan["status"] = "interrupted"
        app.board.append({"id": "old", "owner": "planner", "status": "interrupted"})
        async def worker(*args, **kwargs):
            self.plan["status"] = "stopping"
        with patch.object(app, "run_agent", side_effect=worker) as run, patch.object(
                app, "interrupted", {"plan": True, "tasks": ["old"]}):
            await app.resume_work("editor")
            async with asyncio.timeout(5):
                while self.plan["status"] != "stopped":
                    await asyncio.sleep(.01)
            self.assertEqual(run.await_count, 1)
            self.assertEqual(run.await_args.kwargs["task_id"], "old")
            self.assertEqual(len(app.board), 1)

    async def test_missing_source_stops_before_dispatch(self):
        (self.root / "src").rename(self.root / "offline")
        with patch.object(app, "run_agent", new_callable=AsyncMock) as run:
            await app.run_plan()
            run.assert_not_called()
        self.assertEqual(self.plan["status"], "stopped")
        self.assertIn("workspace/src", self.plan["checkpoint_error"])

    def test_daily_limit_and_reset(self):
        with patch.object(app, "CONFIG", {"daily_helper_jobs": {"default": 4, "critic": 1}}), \
             patch.object(app, "usage", {}), patch.object(app, "save_session"):
            self.assertIsNone(app.reserve_helper_job("critic"))
            self.assertTrue(app.reserve_helper_job("critic"))
            self.assertIsNone(app.reserve_helper_job("planner"))
            app.usage["helper_jobs"]["critic"]["date"] = "yesterday"
            self.assertIsNone(app.reserve_helper_job("critic"))


class PhaseGateTests(unittest.IsolatedAsyncioTestCase):
    """A failed task (e.g. a required Luau logic check) must stop the plan at that phase."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "src").mkdir()
        (self.root / "src/main.luau").write_text("original")
        self.plan = {"status": "running", "phase": 1, "tasks": [
            {"phase": 1, "agent": "scripter", "task": "coins + ledger"},
            {"phase": 2, "agent": "ui", "task": "coin HUD"}]}
        self.board = []
        changes = patch.multiple(app, ROOT=self.root, WORKSPACE=self.root, plan=self.plan,
                                 board=self.board, push_plan=AsyncMock(), push_board=AsyncMock(),
                                 emit=AsyncMock(), log=lambda *args: None, save_plan=lambda: None)
        changes.start()
        self.addCleanup(changes.stop)
        self.fail_scripter = True

    async def worker(self, aid, text, **kw):
        if aid == "director":
            return "summary"
        bad = aid == "scripter" and self.fail_scripter
        app.board_set(kw["task_id"], "blocked" if bad else "done",
                      "Luau logic check failed: Ledger expected 10 coins, got 0" if bad else "ok")

    def agents_called(self, run):
        return [c.args[0] for c in run.call_args_list]

    async def test_failed_check_stops_plan(self):
        with patch.object(app, "run_agent", side_effect=self.worker) as run:
            await app.run_plan()
            await asyncio.sleep(0)
        self.assertEqual(self.agents_called(run), ["scripter"])          # phase 2 never dispatched, no director summary
        self.assertEqual(self.plan["status"], "blocked")
        self.assertEqual(self.plan["phase"], 1)
        item = self.board[0]
        self.assertEqual(item["status"], "blocked")
        self.assertIn("Ledger", item["note"])
        self.assertEqual(self.plan["blocked"], [{"id": item["id"], "agent": "scripter", "task": "coins + ledger",
                                                 "status": "blocked", "reason": item["note"]}])

    async def test_retry_reruns_only_the_blocked_task_then_finishes(self):
        with patch.object(app, "run_agent", side_effect=self.worker):
            await app.run_plan()
        first_id = self.board[0]["id"]
        self.fail_scripter = False
        with patch.object(app, "run_agent", side_effect=self.worker) as run:
            self.assertTrue(await app.retry_plan("Neo"))
            async with asyncio.timeout(5):
                while self.plan["status"] != "done":
                    await asyncio.sleep(.01)
            await asyncio.sleep(0)
        self.assertEqual(self.agents_called(run), ["scripter", "ui", "director"])
        self.assertEqual(run.call_args_list[0].kwargs["task_id"], first_id)   # same board item, not a duplicate
        self.assertEqual([b["status"] for b in self.board], ["done", "done"])
        self.assertNotIn("blocked", self.plan)

    async def test_retry_only_when_blocked(self):
        self.assertFalse(await app.retry_plan("Neo"))

    async def test_clean_two_phase_plan_completes(self):
        self.fail_scripter = False
        with patch.object(app, "run_agent", side_effect=self.worker) as run:
            await app.run_plan()
            await asyncio.sleep(0)
        self.assertEqual(self.agents_called(run), ["scripter", "ui", "director"])
        self.assertEqual(self.plan["status"], "done")
        self.assertNotIn("blocked", self.plan)
