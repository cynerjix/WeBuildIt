"""Game tabs: creating games, switching between them, and refusing to switch while helpers work."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app


class GamesTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        shutil.copytree(app.ROOT / "game-template", root / "game-template")
        shutil.copytree(app.ROOT / "game-template", root / "workspace")
        (root / "workspace" / ".claude" / "skills" / "demo-skill").mkdir(parents=True)
        (root / "workspace" / ".claude" / "skills" / "demo-skill" / "SKILL.md").write_text("x")
        self.old = {k: getattr(app, k) for k in ("WORKSPACE", "VAULT", "BOARD_FILE", "STATE_FILE", "ASSET_FILE", "ASSET_LUAU",
                                                 "UPLOADS", "SCREENS", "PLAN_FILE", "AUDIT_FILE", "ENGINE_FILE", "QUICK_FILE", "PREVIEWS")}
        self.old_state = {"board": app.board, "plan": app.plan, "assets": app.assets, "engines": app.engines}
        self.addCleanup(self.restore)
        p = patch.multiple(app, ROOT=root, GAMES_FILE=root / "games.json", TEMPLATE=root / "game-template", emit=AsyncMock())
        p.start()
        self.addCleanup(p.stop)
        app.apply_game_paths("main")
        app.reload_game_state()

    def restore(self):
        for k, v in self.old.items():
            setattr(app, k, v)
        for k, v in self.old_state.items():
            setattr(app, k, v)
        app.reload_game_state()

    async def test_switching_refreshes_skills_and_drops_retired_ones(self):
        slug = app.create_game("Old Game")
        old = self.root / "games" / slug / ".claude" / "skills"
        for name in ("roblox-lighting", "my-own-skill"):
            (old / name).mkdir(parents=True)
            (old / name / "SKILL.md").write_text("x")
        (self.root / "workspace" / ".claude" / "skills" / "roblox-ui").mkdir()
        (self.root / "workspace" / ".claude" / "skills" / "roblox-ui" / "SKILL.md").write_text("v3")
        self.assertIsNone(await app.switch_game(slug, "Neo"))
        self.assertTrue((old / "roblox-ui" / "SKILL.md").exists())          # new skill arrives
        self.assertFalse((old / "roblox-lighting").exists())                # retired v2 skill removed
        self.assertTrue((old / "my-own-skill").exists())                    # anything else is left alone

    async def test_new_game_is_separate_and_switching_back_restores(self):
        app.board.append({"id": "T1", "title": "main game task", "owner": "scripter", "by": "Neo", "status": "todo", "note": ""})
        app.save_board()
        app.history["scripter"].append({"role": "me", "text": "hello main"})
        slug = app.create_game("Fishing Sim!")
        self.assertEqual(slug, "fishing-sim")
        self.assertTrue((self.root / "games" / slug / ".claude" / "skills" / "demo-skill" / "SKILL.md").exists())
        self.assertFalse((self.root / "games" / slug / "vault" / "board.json").exists())
        self.assertEqual(json.loads((self.root / "games" / slug / "default.project.json").read_text())["name"], slug)
        self.assertIsNone(await app.switch_game(slug, "Neo"))
        self.assertEqual(app.WORKSPACE, self.root / "games" / slug)
        self.assertEqual(app.board, [])
        self.assertEqual(app.history["scripter"], [])
        app.board.append({"id": "T2", "title": "fishing task", "owner": "ui", "by": "Neo", "status": "todo", "note": ""})
        app.save_board()
        self.assertIsNone(await app.switch_game("main", "Neo"))
        self.assertEqual([b["id"] for b in app.board], ["T1"])
        self.assertEqual(app.history["scripter"][-1]["text"], "hello main")
        names = {g["slug"]: g for g in app.games_summary()}
        self.assertEqual(names[slug]["name"], "Fishing Sim!")
        self.assertEqual(names[slug]["open"], 1)
        self.assertTrue(names["main"]["active"])
        self.assertEqual(app.create_game("Fishing Sim!"), "fishing-sim-2")

    async def test_cannot_switch_while_helpers_work(self):
        slug = app.create_game("Tower Defense")
        app.stats["modeler"]["status"] = "working"
        try:
            err = await app.switch_game(slug, "Neo")
        finally:
            app.stats["modeler"]["status"] = "idle"
        self.assertIn("still working", err)
        self.assertEqual(app.active_game(), "main")

    async def test_usage_stays_shared_between_games(self):
        app.usage["log"].append([1, 0.5, "claude"])
        slug = app.create_game("Obby")
        await app.switch_game(slug, "Neo")
        self.assertIn([1, 0.5, "claude"], app.usage["log"])

    async def test_bad_names_and_unknown_games(self):
        with self.assertRaises(ValueError):
            app.create_game("   ")
        self.assertEqual(app.slugify("../../etc", set()), "etc")
        self.assertIn("doesn't exist", await app.switch_game("nope", "Neo"))


if __name__ == "__main__":
    unittest.main()
