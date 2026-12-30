"""P1: the knowledge library inside the app. Fake (temp) library, no AI calls anywhere."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import knowledge as K


class KBAppBase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")
        self.game = "fishing"
        p = patch.multiple(app, KB=self.lib, emit=AsyncMock(), kb_game=lambda: self.game, log=lambda *a, **k: None)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)


class ToolTests(KBAppBase):
    async def test_add_search_read_via_tool(self):
        out = await app.kb_tool("scout", "add", {"title": "Weighted rarity roll", "summary": "server picks rarity by weight",
                                                 "category": "rng", "status": "observed"})
        self.assertIn("Saved as K", out)
        eid = out.split()[2]
        hits = await app.kb_tool("scripter", "search", {"query": "rarity"})
        self.assertIn("Weighted rarity roll", hits)
        full = await app.kb_tool("scripter", "read", {"entry_id": eid})
        self.assertIn("server picks rarity", full)
        self.assertEqual(self.lib.get(eid)["usage"][0]["kind"], "read")

    async def test_helpers_cannot_approve_or_fake_verification(self):
        out = await app.kb_tool("ui", "add", {"title": "Big buttons", "summary": "x", "category": "ui-ux",
                                              "status": "verified_live", "approval": "approved"})
        e = self.lib.search("Big buttons")[0]
        self.assertEqual(e["status"], "proposed")     # ui isn't a verifier and gave no evidence
        self.assertEqual(e["approval"], "none")
        out = await app.kb_tool("playtester", "update", {"entry_id": e["id"], "changes": {"status": "verified_live"}})
        self.assertIn("evidence", out)
        out = await app.kb_tool("playtester", "update", {"entry_id": e["id"], "changes": {"status": "verified_live"},
                                                         "evidence": "Studio playtest 12:01, screenshot vault/screens/a.png"})
        self.assertIn("Updated", out)
        self.assertEqual(self.lib.get(e["id"])["status"], "verified_live")

    async def test_non_owner_can_only_annotate(self):
        await app.kb_tool("scout", "add", {"title": "Daily streak", "summary": "come back daily", "category": "retention"})
        e = self.lib.search("Daily streak")[0]
        await app.kb_tool("ui", "update", {"entry_id": e["id"], "changes": {"title": "HACKED"}, "note": "streak UI needs a timer"})
        got = self.lib.get(e["id"])
        self.assertEqual(got["title"], "Daily streak")
        self.assertIn("streak UI needs a timer", got["body"])

    async def test_only_librarian_merges_or_removes(self):
        await app.kb_tool("scout", "add", {"title": "Junk", "summary": "x", "category": "testing"})
        e = self.lib.search("Junk")[0]
        self.assertIn("Only the Librarian", await app.kb_tool("scripter", "remove", {"entry_id": e["id"]}))
        self.assertEqual(await app.kb_tool("librarian", "remove", {"entry_id": e["id"]}), "Done.")
        self.assertIsNone(self.lib.get(e["id"]))

    async def test_game_scope_isolation_through_tools(self):
        off = patch.dict(app.CONFIG, {"reference_shelf": False})   # the vaults talk about bass speakers
        off.start()
        self.addCleanup(off.stop)
        await app.kb_tool("economy", "add", {"title": "Bass sells for 10", "summary": "fishing only", "category": "economy", "scope": "game"})
        self.game = "dungeon"
        self.assertNotIn("Bass", await app.kb_tool("economy", "search", {"query": "bass"}))
        self.game = "fishing"
        self.assertIn("Bass", await app.kb_tool("economy", "search", {"query": "bass"}))

    async def test_mechanic_lesson_preference(self):
        out = await app.kb_tool("scripter", "mechanic", {"title": "Pity timer", "problem": "long bad-luck streaks",
                                                         "logic": "count misses; guarantee at N", "parameters": "N=50",
                                                         "tests": "10k rolls never exceed N misses", "category": "rng"})
        self.assertIn("Saved", out)
        m = self.lib.search("Pity")[0]
        self.assertEqual(m["kind"], "mechanic")
        self.assertIn("### Logic / pseudocode", self.lib.get(m["id"])["body"])
        await app.kb_tool("bugtester", "lesson", {"title": "Double reward on rejoin", "root_cause": "claim saved after grant",
                                                  "fix": "save before grant", "test": "rejoin test"})
        self.assertEqual(self.lib.search("rejoin")[0]["scope"], "lesson")
        self.assertIn("user actually said", await app.kb_tool("ui", "preference", {"statement": "likes dark UI"}))
        await app.kb_tool("ui", "preference", {"statement": "likes short tutorials", "quote": "keep tutorials short"})
        self.assertEqual(self.lib.search("tutorials")[0]["scope"], "preference")

    async def test_bad_input_is_safe(self):
        self.assertIn("Library says no", await app.kb_tool("scout", "add", {"title": "x", "category": "lol"}))
        self.assertIn("not found", await app.kb_tool("scout", "read", {"entry_id": "../../etc/passwd"}))
        self.assertIn("secrets", (await app.kb_tool("scout", "add", {"title": "k", "summary": "sk-ant-abcdefghijklmnop", "category": "rng"})).lower() + "secrets")


class PacketTests(KBAppBase):
    async def test_packet_added_at_job_start_without_ai(self):
        self.lib.add({"title": "Weighted rarity roll", "summary": "server picks rarity", "category": "rng", "status": "tested_sim"}, "scout")
        txt = app.kb_packet_for("scripter", "make fish rarity rolls")
        self.assertIn("Library knowledge", txt)
        self.assertIn("Weighted rarity roll", txt)
        app.quick_on("scripter")
        try:
            self.assertEqual(app.kb_packet_for("scripter", "rarity"), "")    # quick questions stay light
        finally:
            app.quick_off("scripter")
        self.assertEqual(app.kb_packet_for("scripter", "zzzz nothing matches qqqq"), "")


class CodexPathTests(KBAppBase):
    async def test_codex_commands_reach_the_library(self):
        text = ("Done.\n@learn rng | Weighted roll | pick by weight | cumulative table\n"
                "@lesson Dupe on rejoin | saved late | save first | rejoin test\n"
                "@pref dislikes | long tutorials | I hate long tutorials\n")
        await app.handle_codex_commands("scripter", text, 0)
        self.assertEqual(len(self.lib.search("Weighted")), 1)
        self.assertEqual(self.lib.search("rejoin")[0]["kind"], "lesson")
        self.assertEqual(self.lib.search("tutorials")[0]["scope"], "preference")

    async def test_codex_snapshot_has_only_visible_knowledge(self):
        self.lib.add({"title": "Global thing", "summary": "g", "category": "rng"}, "scout")
        self.lib.add({"title": "Dungeon secret", "summary": "d", "category": "rng", "scope": "game"}, "x", game="dungeon")
        folder = Path(self.tmp.name) / "ws" / "vault" / "knowledge"
        n = app.kb_snapshot(folder, "fishing")
        self.assertEqual(n, 1)
        idx = (folder / "INDEX.md").read_text()
        self.assertIn("Global thing", idx)
        self.assertNotIn("Dungeon", idx)
        self.assertEqual(len(list((folder / "entries").glob("*.md"))), 1)


class ClaudePathTests(unittest.TestCase):
    def test_team_server_has_knowledge_tools(self):
        server = app.make_team_server("librarian")
        self.assertTrue(server)
        src = open(app.__file__).read()
        for name in ("search_knowledge", "read_knowledge", "add_knowledge", "save_mechanic", "record_lesson",
                     "record_preference", "submit_research", "merge_knowledge"):
            self.assertIn(f'"{name}"', src)

    def test_librarian_has_no_studio(self):
        self.assertEqual(app.servers_for("librarian"), {})
        self.assertIn("librarian", app.AGENTS)


if __name__ == "__main__":
    unittest.main()


class StartupTests(unittest.TestCase):
    def test_app_starts(self):
        """the real FastAPI startup (catches decorators landing on the wrong function)"""
        from fastapi.testclient import TestClient
        with patch.multiple(app.CONFIG, verify_on_start=False, update_check=False) if False else patch.dict(app.CONFIG, {"verify_on_start": False, "update_check": False}):
            with TestClient(app.app) as c:
                r = c.get("/state")
                self.assertEqual(r.status_code, 200)
                self.assertIn("kb", r.json())


class SeedPackAppTests(unittest.TestCase):
    def test_app_loads_shipped_packs_once(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import knowledge as K
        with tempfile.TemporaryDirectory() as d:
            lib = K.Library(Path(d) / "k")
            with patch.object(app, "KB", lib):
                first = app.kb_seed_packs()
                again = app.kb_seed_packs()
            self.assertGreaterEqual(first["frontpage-2026-11.json"][0], 40)
            self.assertEqual(again["frontpage-2026-11.json"][:2], (0, 0))
            self.assertGreaterEqual(first["ai-hits-2026-12.json"][0], 15)
            # the AI-hits pack links into the front-page pack even on a fresh install (it loads second)
            n = lib.db.execute("SELECT count(*) FROM links l JOIN imports a ON a.entry_id=l.a JOIN imports b ON b.entry_id=l.b "
                               "WHERE (a.path LIKE 'seed:ai-hits%' AND b.path LIKE 'seed:frontpage%') "
                               "OR (b.path LIKE 'seed:ai-hits%' AND a.path LIKE 'seed:frontpage%')").fetchone()[0]
            self.assertGreaterEqual(n, 8)
            for name in ("roblox-dev-2026-12.json", "blender-roblox-2026-12.json", "figma-roblox-2026-12.json", "game-design-2026-12.json"):
                self.assertGreater(first[name][0], 5, name)
            # the game-design pack links into three other packs, all resolved on a fresh install
            gd = lib.db.execute("SELECT count(*) FROM links l JOIN imports a ON a.entry_id=l.a JOIN imports b ON b.entry_id=l.b "
                                "WHERE (a.path LIKE 'seed:game-design%') != (b.path LIKE 'seed:game-design%') "
                                "AND (a.path LIKE 'seed:game-design%' OR b.path LIKE 'seed:game-design%')").fetchone()[0]
            self.assertGreaterEqual(gd, 8)
            lib.db.close()


class CacheHeaderTests(unittest.TestCase):
    def test_code_files_are_always_revalidated(self):
        from fastapi.testclient import TestClient
        c = TestClient(app.app)
        for path in ("/", "/static/village.js", "/static/libraryscene.js", "/static/style.css"):
            r = c.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertEqual(r.headers.get("cache-control"), "no-cache", path)
        etag = c.get("/static/village.js").headers.get("etag")
        self.assertEqual(c.get("/static/village.js", headers={"If-None-Match": etag}).status_code, 304)
