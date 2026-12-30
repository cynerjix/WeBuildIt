"""P2: research -> library -> cross-game retrieval.
SIMULATED (labelled): Roblox public data comes from tests_fake/rbx_raw_fixture.json (the sandbox can't reach roblox.com)
and the Scout's answer is a canned reply (no signed-in AI here). Everything else is the real app code."""
import asyncio
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import knowledge as K
import research

FIXTURE = json.loads((Path(__file__).parent / "tests_fake" / "rbx_raw_fixture.json").read_text())
SCOUT_ANSWER = """I studied Test Lootbox Simulator (universe 111) from its page and two gameplay videos.
```json
{"report": {"title": "Test Lootbox Simulator: research report", "summary": "Crate-opening loop with rarity tiers and a luck pass.",
  "body": "## Core loop\\nEarn coins -> open crate -> reveal -> collect."},
 "findings": [{"category": "rng", "title": "Crates show 5 rarity tiers", "summary": "Common to Legendary, legendary glow.",
   "status": "observed", "evidence": "video https://example.com/v 0:42", "sources": ["https://example.com/v"]},
  {"category": "monetization", "title": "2x Luck pass at 199R", "summary": "Luck multiplier pass.", "status": "observed",
   "evidence": "public data"}],
 "mechanics": [{"title": "Weighted rarity roll with pity", "category": "rng", "problem": "fair random rewards without long bad-luck streaks",
   "applicability": "any reward roll", "logic": "server: total=sum(w); r=rng()*total; walk; pity counter guarantees tier >= rare after N",
   "parameters": "weights per tier, pity N", "failure_modes": "client-side rolls are exploitable", "security": "roll on server only",
   "tests": "1e5 rolls match weights within 1%; pity never exceeded", "adaptation": "fish rarity, boss loot, chests"}],
 "unknowns": ["exact drop rates are not public"],
 "sources": [{"url": "https://example.com/v", "title": "gameplay video", "grade": "C"}]}
```"""


def tree_hash(folder):
    h = hashlib.sha256()
    for f in sorted(Path(folder).rglob("*")):
        if f.is_file():
            h.update(str(f).encode() + f.read_bytes())
    return h.hexdigest()


class ResearchUnitTests(unittest.TestCase):
    def test_parse_reference(self):
        self.assertEqual(research.parse_reference("https://www.roblox.com/games/920587237/Adopt-Me")["place_id"], "920587237")
        self.assertEqual(research.parse_reference("920587237")["kind"], "roblox")
        self.assertEqual(research.parse_reference("https://youtu.be/abc")["kind"], "video")
        self.assertEqual(research.parse_reference("https://example.com/article")["kind"], "web")
        self.assertEqual(research.parse_reference("Pet Simulator 99")["kind"], "name")
        self.assertEqual(research.parse_reference("")["kind"], "empty")

    def test_facts_and_brief(self):
        f = research.facts_from_raw(FIXTURE)
        self.assertEqual(f["like_pct"], 90.0)
        self.assertEqual(f["passes"][0], {"name": "2x Luck", "price": 199})
        self.assertIn("2x Luck 199R", research.brief_from_facts(f))

    def test_parse_answer(self):
        data, problems = research.parse_scout_answer(SCOUT_ANSWER)
        self.assertEqual(problems, [])
        self.assertEqual(len(data["mechanics"]), 1)
        self.assertEqual(research.parse_scout_answer("no json here")[0], None)
        self.assertEqual(research.parse_scout_answer("```json\n{bad\n```")[0], None)

    def test_names_match(self):
        self.assertEqual(research.names_match("grow a garden", "Grow a Garden 🌱"), "exact")
        self.assertEqual(research.names_match("Blox Fruits", "[UPDATE] Blox Fruits"), "close")
        self.assertEqual(research.names_match("Hollow Knight", "Pet Simulator 99"), "")
        self.assertEqual(research.names_match("Clash Royale", "Brawl Clash Tycoon"), "")
        self.assertEqual(research.parse_reference("Hollow Knight", roblox=False)["kind"], "outside")
        self.assertEqual(research.parse_reference("https://store.steampowered.com/app/367520", roblox=False)["kind"], "web")

    def test_real_tool_error_is_reported_honestly(self):
        # REAL call to the vendored tool with every web request sent to a closed port, so it fails the same way everywhere
        # (GitHub's test machines can reach roblox.com; the test used to fail there)
        dead = dict.fromkeys(("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"), "http://127.0.0.1:9")
        with tempfile.TemporaryDirectory() as t, patch.dict("os.environ", {**dead, "NO_PROXY": "", "no_proxy": ""}):
            with self.assertRaises(research.ResearchError) as e:
                research.run_rbx_research("920587237", Path(t), timeout=60)
        self.assertTrue(str(e.exception))


class ResearchFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")
        self.game = "lootgame"
        self.ws = Path(self.tmp.name) / "ws"
        (self.ws / "src").mkdir(parents=True)
        (self.ws / "src" / "Main.luau").write_text("print('game')")
        self.runs = []

        async def fake_run_agent(aid, text, source="user", task_id=None, depth=0):
            self.runs.append((aid, text))
            return "ok"

        def fake_rbx(query, out, timeout=120):
            folder = out / "test-lootbox-simulator"
            folder.mkdir(parents=True)
            (folder / "raw.json").write_text(json.dumps(FIXTURE))
            (folder / "details.txt").write_text("details text (simulated)")
            return FIXTURE, "details text (simulated)", folder

        p = patch.multiple(app, KB=self.lib, RESEARCH_DIR=Path(self.tmp.name) / "knowledge" / "research",
                           RESEARCH_JOBS=Path(self.tmp.name) / "knowledge" / "research" / "jobs.json", research_jobs=[],
                           research_tasks={}, emit=AsyncMock(), kb_game=lambda: self.game, WORKSPACE=self.ws,
                           ask=AsyncMock(return_value=SCOUT_ANSWER), run_agent=fake_run_agent, log=lambda *a, **k: None)
        p.start()
        self.addCleanup(p.stop)
        p2 = patch.object(research, "run_rbx_research", side_effect=fake_rbx)
        p2.start()
        self.addCleanup(p2.stop)
        self.addCleanup(self.tmp.cleanup)

    async def run_job(self, ref="https://www.roblox.com/games/222/Test", question=""):
        before = tree_hash(self.ws)
        msg = await app.submit_research(ref, question, False, "Neo")
        self.assertIn("Research started", msg)
        job = app.research_jobs[-1]
        await app.research_tasks[job["id"]]
        self.assertEqual(tree_hash(self.ws), before, "research must not change the game folder")
        return job

    async def test_end_to_end_research_to_library(self):
        job = await self.run_job()
        self.assertEqual(job["status"], "done", job.get("message"))
        self.assertEqual(job["book_id"], "game-u111")
        book = self.lib.book_entries("game-u111", self.game)
        kinds = {e["kind"] for e in book}
        self.assertTrue({"source", "report", "mechanic", "note"} <= kinds)
        snap = next(e for e in book if e["kind"] == "source")
        self.assertEqual(snap["status"], "observed")                     # public data is observed + dated
        mech = next(e for e in book if e["kind"] == "mechanic")
        self.assertEqual(mech["category"], "rng")
        self.assertEqual(mech["scope"], "global")
        report = next(e for e in book if e["kind"] == "report")
        self.assertIn("exact drop rates are not public", self.lib.get(report["id"], self.game)["body"])   # unknowns kept
        self.assertTrue(any(a == "librarian" for a, _ in self.runs))   # one Librarian run to organize
        self.assertEqual(sum(1 for a, _ in self.runs if a == "librarian"), 1)

    async def test_cross_game_retrieval_and_isolation(self):
        await self.run_job()
        private, _ = self.lib.add({"title": "Lootgame crate prices", "summary": "crate 100 coins", "category": "economy", "scope": "game"},
                                  "economy", game="lootgame")
        self.game = "fishinggame"                               # a different genre
        text, ids = self.lib.packet("make fish rarity rolls fair with pity", "scripter", game="fishinggame")
        self.assertIn("Weighted rarity roll with pity", text)
        self.assertNotIn("crate 100 coins", text)
        self.assertNotIn(private["id"], [e["id"] for e in self.lib.search("crate prices", game="fishinggame")])
        self.assertIn(private["id"], [e["id"] for e in self.lib.search("crate prices", game="lootgame")])

    async def test_repeat_research_reuses_and_refreshes(self):
        await self.run_job()
        n1 = self.lib.stats()["entries"]
        job2 = await self.run_job()
        self.assertEqual(job2["book_id"], "game-u111")
        self.assertEqual(self.lib.stats()["entries"], n1)         # same findings are not duplicated
        snap = [e for e in self.lib.book_entries("game-u111", self.game) if e["kind"] == "source"]
        self.assertEqual(len(snap), 1)
        self.assertGreaterEqual(self.lib.get(snap[0]["id"], self.game)["rev"], 2)   # refreshed, history kept

    async def test_unreachable_public_data_still_researches_honestly(self):
        with patch.object(research, "run_rbx_research", side_effect=research.ResearchError("HTTP 0: no network")):
            job = await self.run_job("Some Game Name")
        self.assertEqual(job["status"], "done")
        self.assertIn("no network", app.ask.await_args.args[1])      # the Scout is told the data is missing

    async def test_name_matching_a_different_roblox_game_is_not_used(self):
        """typing a non-Roblox game's name must not record a Roblox copy's data as observed facts"""
        job = await self.run_job(ref="Hollow Knight")
        self.assertEqual(job["status"], "done", job.get("message"))
        self.assertIn("isn't the same name", job["fetch_error"])
        self.assertNotEqual(job["book_id"], "game-u111")
        self.assertFalse([e for e in self.lib.book_entries(job["book_id"], self.game) if e["kind"] == "source"])
        prompt = app.ask.await_args.args[1]
        self.assertIn("was not used", prompt)

    async def test_not_roblox_switch_skips_roblox_entirely(self):
        before = tree_hash(self.ws)
        msg = await app.submit_research("Vampire Survivors", "", False, "Neo", not_roblox=True)
        self.assertIn("Research started", msg)
        job = app.research_jobs[-1]
        await app.research_tasks[job["id"]]
        self.assertEqual(tree_hash(self.ws), before)
        self.assertEqual(job["status"], "done", job.get("message"))
        research.run_rbx_research.assert_not_called()
        self.assertIn("NOT a Roblox game", app.ask.await_args.args[1])

    async def test_codex_and_tool_paths_pass_the_switch(self):
        with patch.object(app, "submit_research", AsyncMock(return_value="ok")) as sr:
            await app.kb_tool("scout", "research", {"reference": "Celeste", "not_roblox": True})
            self.assertTrue(sr.await_args.kwargs["not_roblox"])
            await app.handle_codex_commands("planner", "@research Celeste | how does dash feel? | not roblox", 0)
            self.assertTrue(sr.await_args.kwargs["not_roblox"])

    async def test_bad_scout_answer_kept_as_unstructured(self):
        app.ask.return_value = "I couldn't format it, sorry. Crates have tiers."
        job = await self.run_job()
        self.assertIn("warnings", job["message"])
        self.assertTrue(self.lib.search("unstructured"))

    async def test_cancel(self):
        gate = asyncio.Event()

        async def slow(*a, **k):
            await gate.wait()
            return SCOUT_ANSWER
        app.ask.side_effect = slow
        await app.submit_research("Slow Game", "", False, "Neo")
        job = app.research_jobs[-1]
        await asyncio.sleep(0.05)
        await app.cancel_research(job["id"], "Neo")
        with self.assertRaises(asyncio.CancelledError):
            await app.research_tasks[job["id"]]
        self.assertEqual(job["status"], "cancelled")
        self.assertNotIn("scout", app.research_only)

    async def test_limits_and_validation(self):
        self.assertIn("Give a game", await app.submit_research("", "", False, "Neo"))

    async def test_apply_mechanic_goes_through_planner(self):
        await self.run_job()
        mech = next(e for e in self.lib.book_entries("game-u111", self.game) if e["kind"] == "mechanic")
        self.game = "fishinggame"
        msg = await app.apply_mechanic(mech["id"], "use it for fish rarity", "Neo")
        await asyncio.sleep(0)
        self.assertIn("Planner", msg)
        planner = [t for a, t in self.runs if a == "planner"][-1]
        self.assertIn("Submit the plan for approval", planner)
        self.assertIn(f'record_application("{mech["id"]}"', planner)
        self.assertEqual(self.lib.get(mech["id"], "fishinggame")["usage"][0]["kind"], "requested")

    async def test_persists_after_restart(self):
        await self.run_job()
        self.lib.close()
        lib2 = K.Library(Path(self.tmp.name) / "knowledge")
        self.assertTrue(lib2.search("rarity roll pity"))
        jobs = json.loads((Path(self.tmp.name) / "knowledge" / "research" / "jobs.json").read_text())
        self.assertEqual(jobs[-1]["status"], "done")
        lib2.close()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")


class ResearchModeTests(unittest.IsolatedAsyncioTestCase):
    async def test_scout_cannot_write_files_during_research(self):
        can = app.make_permission("scout")
        app.research_only.add("scout")
        try:
            res = await can("Write", {"file_path": str(app.WORKSPACE / "vault" / "x.md")}, None)
        finally:
            app.research_only.discard("scout")
        self.assertEqual(type(res).__name__, "PermissionResultDeny")


if __name__ == "__main__":
    unittest.main()
