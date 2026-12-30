import asyncio
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
import app
from checkpoints import save_checkpoint, commit_checkpoint, restore_checkpoint
from roadmap import GENRES, ROLE_VIEWS, lane_diff, logic_gate, role_data, template_tasks


class RoadmapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root / "workspace"
        self.work.mkdir()
        (self.work / "src").mkdir()
        (self.work / "src/module.luau").write_text("old")
        self.vault = self.work / "vault"
        self.vault.mkdir()
        self.checkpoint = self.root / "checkpoints" / ("a" * 32 + ".zip")
        self.client = TestClient(app.app)

    def test_git_restore_diff_and_preundo_backup(self):
        (self.work / "world.rbxl").write_bytes(b"place")
        save_checkpoint(self.work, self.checkpoint)
        commit_checkpoint(self.checkpoint, self.checkpoint.stem)
        commit_checkpoint(self.checkpoint, self.checkpoint.stem)
        repo = self.checkpoint.parent / "source-history"
        self.assertEqual(subprocess.check_output(["git", "show", self.checkpoint.stem + ":src/module.luau"], cwd=repo), b"old")
        (self.work / "src/module.luau").write_text("new")
        (self.work / "world.rbxl").write_bytes(b"changed place")
        (self.work / "src/added").touch()
        self.assertIn("+new", lane_diff(self.work, self.checkpoint, ["src/"]))
        backup = restore_checkpoint(self.work, self.checkpoint)
        self.assertEqual((self.work / "src/module.luau").read_text(), "old")
        self.assertFalse((self.work / "src/added").exists())
        self.assertEqual((self.work / "world.rbxl").read_bytes(), b"place")
        with ZipFile(self.checkpoint.parent / (backup + ".zip")) as z:
            self.assertEqual(z.read("world.rbxl"), b"changed place")

    def test_genres_role_views_and_quality_gates(self):
        self.assertEqual(set(ROLE_VIEWS), set(app.AGENTS))
        for genre, (_, preset, _) in GENRES.items():
            tasks, _ = app.add_quality_gates(template_tasks(genre, preset))
            self.assertTrue(all(t["agent"] in app.AGENTS for t in tasks))
            self.assertEqual(max(t["phase"] for t in tasks), max(t["phase"] for t in tasks if t["agent"] == "playtester"))
            self.assertTrue(any(t["agent"] == "vfx" and "Polish" in t["task"] for t in tasks))
        self.assertEqual(role_data("economy", app.VAULT)["prices"]["speed_boots"], 100)

    def test_budget_and_routing(self):
        config = {"daily_helper_usd": {"default": 1}, "job_models": {"claude": {"simple": "cheap", "strong": "deep"}}}
        with patch.object(app, "CONFIG", config), patch.object(app, "usage", {}):
            entry, remaining, error = app.job_budget("ui", "claude")
            self.assertIsNone(error)
            self.assertEqual(remaining, 1)
            entry["spent"] = .25
            self.assertEqual(app.job_budget("ui", "claude")[1], .75)
            entry["reserved"] = .75
            self.assertTrue(app.job_budget("ui", "claude")[2])
            self.assertTrue(app.job_budget("ui", "codex")[2])
            self.assertEqual(app.model_for("ui", "claude", "List buttons"), "cheap")
            self.assertEqual(app.model_for("ui", "claude", "Review the UI"), "cheap")   # words don't pick the model
            self.assertEqual(app.model_for("ui", "claude", "Review the UI", retry=True), "deep")   # a failure does
            self.assertEqual(app.model_for("critic", "claude", "List buttons"), "deep")

    def test_template_rules_and_editor_boundary(self):
        with patch.multiple(app, VAULT=self.vault, RULES_FILE=self.root / "rules", plan=None, push_plan=AsyncMock()):
            response = self.client.post("/plan/template", json={"genre": "Obby"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(app.plan["status"], "pending")
            self.assertIn("checkpoint", (self.vault / "plan.md").read_text())
            self.assertEqual(self.client.post("/plan/template", json={"genre": "Tycoon"}).status_code, 409)
            self.assertEqual(self.client.post("/helper/ui/rules", json={"rule": "Use large controls"}).status_code, 200)
            self.assertEqual(self.client.get("/helper/ui/desk").json()["rule"], "Use large controls")
            with patch.object(app, "role_of", return_value="viewer"):
                self.assertEqual(self.client.post("/plan/undo", json={}).status_code, 403)

    def test_reuse_approved_installer(self):
        folder = self.work / "installers"
        folder.mkdir()
        (folder / "Torch.lua").write_text("return 42")
        with patch.multiple(app, WORKSPACE=self.work, PARTS=self.root / "library",
                            preview_list=MagicMock(return_value=[{"name":"Torch","status":"approved","author":"modeler"}])):
            key = self.client.post("/parts/save",json={"name":"Torch"}).json()["parts"][0]
            path = self.client.post("/parts/reuse",json={"part":key}).json()["path"]
            self.assertEqual((self.work / path).read_text(), "return 42")

    def test_reference_report_reaches_planner(self):
        with patch.multiple(app, VAULT=self.vault, WORKSPACE=self.work, ask=AsyncMock(return_value="Observed loop and UI; monetization unknown."),
                            run_agent=AsyncMock(), reference_busy=True):
            asyncio.run(app.reference_job("https://www.roblox.com/games/123", ["vault/uploads/example.png"]))
            self.assertIn("- image vault/uploads/example.png", app.ask.await_args.args[1])
            report = next((self.vault / "research").glob("reference-*.md"))
            self.assertIn(report.read_text(), app.run_agent.await_args.args[1])
            self.assertEqual(app.run_agent.await_args.args[0], "planner")
            self.assertFalse(app.reference_busy)

    def test_job_runner_sets_budget_and_records_failed_turn_cost(self):
        class Client:
            async def connect(self): pass
            async def disconnect(self): pass
            async def query(self, text): self.prompt = text
            async def receive_response(self):
                yield app.ResultMessage(subtype="error_max_budget_usd", duration_ms=1,
                    duration_api_ms=1, is_error=True, num_turns=1, session_id="test", total_cost_usd=.2)

        conf = {"daily_helper_usd": {"ui": .2}, "job_models": {"claude": {"simple": "lite"}}}
        fake = Client()
        with patch.multiple(app, CONFIG=conf, usage={"limit_hit":None,"log":[]},
                            clients={}, sessions={}, history={"ui":[]}, stats={"ui":dict(app.stats["ui"])},
                            emit=AsyncMock(), save_session=MagicMock(), engine_of=lambda _: "claude",
                            helper_rules=lambda: {"ui": "Use large buttons."},
                            ClaudeSDKClient=MagicMock(return_value=fake)):
            asyncio.run(app.run_agent("ui", "List buttons"))
            options = app.ClaudeSDKClient.call_args.kwargs["options"]
            self.assertEqual((options.model, options.max_budget_usd), ("lite", .2))
            self.assertIn("Use large buttons.", fake.prompt)
        # Library pages full of words like "design"/"security" must not push a simple job to the strong model
        fake2 = Client()
        with patch.multiple(app, CONFIG=conf, usage={"limit_hit":None,"log":[]},
                            clients={}, sessions={}, history={"ui":[]}, stats={"ui":dict(app.stats["ui"])},
                            emit=AsyncMock(), save_session=MagicMock(), engine_of=lambda _: "claude",
                            helper_rules=lambda: {}, kb_packet_for=lambda a, t: "Library: design review security audit\n",
                            ClaudeSDKClient=MagicMock(return_value=fake2)):
            asyncio.run(app.run_agent("ui", "List buttons"))
            self.assertEqual(app.ClaudeSDKClient.call_args.kwargs["options"].model, "lite")
            self.assertIn("Library: design review", fake2.prompt)
            self.assertEqual(app.usage["helper_usd"]["ui"]["spent"], .2)
            asyncio.run(app.run_agent("ui", "List buttons again"))
            self.assertEqual(app.ClaudeSDKClient.call_count, 1)

    @unittest.skipUnless(shutil.which("luau"), "Install Luau CLI to exercise the real gate")
    def test_luau_gate_fails_on_real_regression(self):
        shutil.copytree(app.WORKSPACE / "src", self.work / "src", dirs_exist_ok=True)
        shutil.copytree(app.WORKSPACE / "tests", self.work / "tests")
        self.assertEqual(asyncio.run(logic_gate(self.work)), "")
        ledger = self.work / "src/server/playerdata/Ledger.luau"
        ledger.write_text(ledger.read_text().replace("data.Coins += amount", "data.Coins += 0"))
        self.assertIn("game_logic.luau", asyncio.run(logic_gate(self.work)))
