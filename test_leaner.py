"""Fewer tokens: model tiers, cut logs and pictures (full copy kept, scripts never cut), task briefs, fresh conversations."""
import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image

import app
import leaner


def png(w, h):
    b = io.BytesIO()
    Image.new("RGB", (w, h), "red").save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


class LeanerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "out"

    def trim(self, parts, tool="mcp__robloxstudio__get_runtime_logs", aid="scripter"):
        return leaner.trim_result(parts, self.dir, "vault/state/tool-output", aid, tool)

    def test_model_goes_by_role_and_failure_not_words(self):
        with patch.dict(app.CONFIG, {"job_models": {"claude": {"simple": "s", "strong": "S"}}, "strong_roles": ["planner", "scripter"]}):
            self.assertEqual(app.model_for("ui", "claude", "design and review the plan"), "s")
            self.assertEqual(app.model_for("planner", "claude", "hi"), "S")
            self.assertEqual(app.model_for("ui", "claude", "button", retry=True), "S")
            app.quick_jobs["scripter"] += 1
            self.addCleanup(app.quick_jobs.pop, "scripter", None)
            self.assertEqual(app.model_for("scripter", "claude", "is X done?"), "s")   # a teammate's quick question

    def test_long_log_keeps_errors_and_a_full_copy(self):
        lines = [f"line {i} all fine, nothing to see here" for i in range(900)]
        lines[450] = "Shop:12: attempt to index nil with 'Coins'"
        text = "\n".join(lines)
        out = self.trim([{"type": "text", "text": text}])[0]["text"]
        self.assertLess(len(out), 9000)
        self.assertIn("attempt to index nil", out)
        self.assertTrue(out.startswith("line 0") and out.endswith(lines[-1]))
        self.assertEqual(next(self.dir.glob("*.txt")).read_text(), text)

    def test_scripts_and_short_results_are_never_cut(self):
        long = [{"type": "text", "text": "local x = 1\n" * 2000}]
        for tool in ("mcp__robloxstudio__get_script_source", "mcp__robloxstudio__grep_scripts", "mcp__Roblox_Studio__run_code", "mcp__robloxstudio__get_roblox_docs"):
            self.assertIsNone(self.trim(long, tool), tool)
        self.assertIsNotNone(self.trim(long, "mcp__robloxstudio__capture_script_profiler"))
        self.assertIsNone(self.trim([{"type": "text", "text": "ok"}]))
        self.assertIsNone(self.trim(None))

    def test_screenshots_shrink_both_formats(self):
        for part, get in (({"type": "image", "data": png(1920, 1080), "mimeType": "image/png"}, lambda p: p["data"]),
                          ({"type": "image", "source": {"type": "base64", "data": png(1920, 1080), "media_type": "image/png"}}, lambda p: p["source"]["data"])):
            out = self.trim([part])
            self.assertEqual(max(Image.open(io.BytesIO(base64.b64decode(get(out[0])))).size), leaner.SHOT_EDGE)
            self.assertIn("Full size: vault/state/tool-output/", out[1]["text"])
            sharp = self.trim([part], aid="critic")
            self.assertEqual(max(Image.open(io.BytesIO(base64.b64decode(get(sharp[0])))).size), leaner.SHOT_EDGE_SHARP)
        self.assertIsNone(self.trim([{"type": "image", "data": png(667, 375), "mimeType": "image/png"}]))   # phone size stays exact
        self.assertEqual(Image.open(next(self.dir.glob("*.png"))).size, (1920, 1080))

    def test_brief(self):
        b = leaner.brief([{"status": "ok", "task": "[Task T1 from Director] Add coins", "result": "DONE: added", "files": ["src/a.luau"]}], ["used remotes"], ["Shop"])
        for want in ("Add coins -> added", "src/a.luau", "used remotes", "Shop"):
            self.assertIn(want, b)
        self.assertEqual(leaner.brief([], [], []), "")


class FreshTaskTests(unittest.IsolatedAsyncioTestCase):
    async def test_new_task_new_conversation_follow_up_same(self):
        with patch.multiple(app, sessions={"ui": "s1"}, codex_threads={"ui": "c1"}, clients={}, talk_task={}, drop_client=AsyncMock(),
                            task_brief=lambda a, t: "BRIEF\n"):
            self.assertEqual(await app.fresh_start("ui", None), "")          # a chat message: keep talking
            self.assertEqual(app.sessions, {"ui": "s1"})
            self.assertEqual(await app.fresh_start("ui", "T1"), "BRIEF\n")
            self.assertEqual((app.sessions, app.codex_threads), ({}, {}))
            app.sessions["ui"] = "s2"
            self.assertEqual(await app.fresh_start("ui", "T1"), "")          # fix round of the same task
            self.assertEqual(await app.fresh_start("ui", None), "")          # the user's correction right after
            self.assertEqual(app.sessions, {"ui": "s2"})
            with patch.dict(app.CONFIG, {"fresh_tasks": False}):
                self.assertEqual(await app.fresh_start("ui", "T2"), "")
            self.assertEqual(app.sessions, {"ui": "s2"})
            app.sessions.clear()
            self.assertEqual(await app.fresh_start("ui", "T3"), "")          # nothing to forget, nothing to sum up

    async def test_every_listed_skill_exists(self):
        have = {d.name for d in (app.ROOT / "workspace/.claude/skills").iterdir()}
        for aid, a in app.AGENTS.items():
            self.assertLessEqual(set(a["skills"]), have, aid)
            self.assertEqual(app.make_options(aid).skills, a["skills"])


if __name__ == "__main__":
    unittest.main()
