"""Tests for the library, agents-at-once / pause, tasks timing and the one-click Studio check."""
import asyncio
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import library
import verify

FAKE_STUDIO = textwrap.dedent('''
    import json, sys
    mode = sys.argv[1]
    for line in sys.stdin:
        m = json.loads(line); i = m.get("id"); meth = m.get("method")
        if meth == "initialize":
            r = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake-studio"}}
        elif meth == "tools/list":
            tools = [{"name": "get_studio_mode", "inputSchema": {"type": "object"}}]
            if mode != "norun":
                tools.append({"name": "run_code", "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}},
                                                                "required": ["command"]}})
            r = {"tools": tools}
        elif meth == "tools/call":
            name = m["params"]["name"]; code = m["params"]["arguments"].get("command", "")
            if name == "get_studio_mode":
                txt = "Edit mode"
            elif "VILLAGE_QUALITY_AUDIT" in code:
                txt = "VILLAGE_AUDIT " + json.dumps({"verdict": "FIX", "over": ["lights: 50 (budget 40)"],
                                                     "ui": {"totalProblems": 1, "problems": ["tiny button Shop.Close: 30x30 px"]}})
            elif "VillageCheck_" in code:
                txt = "VILLAGE_CHECK PASS" if mode == "good" else "Studio plugin not connected"
            else:
                txt = "ran"
            r = {"content": [{"type": "text", "text": txt}], "isError": mode == "broken"}
        else:
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": i, "result": r}), flush=True)
''')


def store_response():
    return {"creatorStoreAssets": [
        {"asset": {"id": 111, "name": "Oak Tree", "description": "a tree"}, "creator": {"name": "Polyfork"}},
        {"asset": {"id": 222, "name": "Rock"}, "creator": {}},
        {"asset": {}, "creator": {"name": "skip me, no id"}}]}


class LibraryTests(unittest.TestCase):
    def test_search_parses_results_and_thumbnails(self):
        calls = []

        def fetch(url, key=""):
            calls.append(url)
            if "toolbox-service" in url:
                return store_response()
            return {"data": [{"targetId": 111, "state": "Completed", "imageUrl": "https://tr.rbxcdn.com/oak.png"},
                             {"targetId": 222, "state": "Pending", "imageUrl": None}]}

        items = library.search_store("tree", "models", "stylized", fetch=fetch)
        self.assertEqual([(i["id"], i["name"], i["creator"]) for i in items],
                         [("111", "Oak Tree", "Polyfork"), ("222", "Rock", "")])
        self.assertEqual(items[0]["thumb"], "https://tr.rbxcdn.com/oak.png")
        self.assertEqual(items[1]["thumb"], "")
        self.assertIn("searchCategoryType=Model", calls[0])
        self.assertIn("query=tree+stylized+low+poly", calls[0])

    def test_search_errors_are_friendly(self):
        def boom(url, key=""):
            raise OSError("network down")
        with self.assertRaises(library.LibraryError) as e:
            library.search_store("tree", fetch=boom)
        self.assertIn("own assets still work", str(e.exception))
        with self.assertRaises(library.LibraryError):
            library.search_store("   ", fetch=boom)

    def test_thumbnail_failure_still_returns_results(self):
        def fetch(url, key=""):
            if "thumbnails" in url:
                raise OSError("no thumbs")
            return store_response()
        self.assertEqual(len(library.search_store("rock", fetch=fetch)), 2)

    def test_audio_search_skips_thumbnails(self):
        seen = []
        def fetch(url, key=""):
            seen.append(url)
            return store_response()
        library.search_store("coin", "audio", fetch=fetch)
        self.assertEqual(len(seen), 1)
        self.assertIn("searchCategoryType=Audio", seen[0])

    def test_own_assets_and_saving(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws, vault = Path(tmp) / "ws", Path(tmp) / "vault"
            (ws / "models").mkdir(parents=True)
            vault.mkdir()
            (ws / "models" / "Sword.fbx").write_text("x")
            (ws / "models" / "Sword.png").write_bytes(b"png")
            (ws / "installers" / "library").mkdir(parents=True)
            (ws / "installers" / "library" / "coin-shop.lua").write_text("--")
            library.save_item(vault, {"source": "store", "id": "111", "name": "Oak Tree", "kind": "models"})
            library.save_item(vault, {"source": "store", "id": "111", "name": "Oak Tree", "kind": "models"})  # no duplicate
            own = library.own_assets(ws, vault, [{"name": "Coin", "kind": "image", "assetId": "999"}, {"name": "Pending"}])
            kinds = {(o["source"], o["id"]): o for o in own}
            self.assertEqual(len([o for o in own if o["source"] == "store"]), 1)
            self.assertEqual(kinds[("uploaded", "999")]["kind"], "pictures")
            self.assertEqual(kinds[("file", "models/Sword.fbx")]["thumb"], "/files/models/Sword.png")
            self.assertIn(("installer", "coin-shop"), kinds)
            library.unsave_item(vault, "store", "111")
            self.assertEqual(library.load_saved(vault), [])

    def test_add_task_routes_to_the_right_helper_and_strips_scripts(self):
        model = {"source": "store", "id": "111", "name": "Oak Tree", "kind": "models", "creator": "Polyfork"}
        self.assertEqual(library.helper_for(model), "modeler")
        self.assertEqual(library.helper_for({"kind": "audio"}), "sound")
        self.assertEqual(library.helper_for({"kind": "pictures"}), "ui")
        text = library.add_task_text(model, "next to the spawn")
        self.assertIn("LoadAsset(111)", text)
        self.assertIn("Delete every Script", text)
        self.assertIn("next to the spawn", text)
        self.assertIn("request_asset", library.add_task_text({"source": "file", "id": "models/Sword.fbx", "name": "Sword"}))


class QuickSettingsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patches = patch.multiple(app, QUICK_FILE=Path(self.tmp.name) / "quick.json", emit=AsyncMock(), push_stats=AsyncMock())
        patches.start()
        self.addCleanup(patches.stop)
        app.quick.update(at_once=0, paused=False)
        app.running_slots = 0
        self.addCleanup(lambda: app.quick.update(at_once=0, paused=False))

    async def test_agents_at_once_limit_queues_the_rest(self):
        await app.set_quick(at_once=1)
        order = []

        async def job(aid):
            await app.take_slot(aid)
            order.append(("start", aid))
            await asyncio.sleep(0.05)
            order.append(("end", aid))
            await app.give_slot()

        await asyncio.gather(job("scripter"), job("ui"))
        self.assertEqual([o[0] for o in order], ["start", "end", "start", "end"])   # never two at once
        self.assertEqual(app.stats["ui"]["status"], "waiting")   # the second one was shown as in line

    async def test_pause_holds_new_jobs_until_resume(self):
        await app.set_quick(paused=True)
        started = asyncio.Event()

        async def job():
            await app.take_slot("modeler")
            started.set()
            await app.give_slot()

        task = asyncio.create_task(job())
        await asyncio.sleep(0.05)
        self.assertFalse(started.is_set())
        self.assertIn("paused", app.stats["modeler"]["current"])
        await app.set_quick(paused=False)
        await asyncio.wait_for(started.wait(), 1)
        await task
        self.assertEqual(json.loads((Path(self.tmp.name) / "quick.json").read_text())["paused"], False)

    async def test_bad_limit_falls_back_to_no_limit(self):
        await app.set_quick(at_once=7)
        self.assertEqual(app.quick["at_once"], 0)

    async def test_task_start_time_is_recorded(self):
        with patch.object(app, "board", []):
            it = app.board_add("make coins", "scripter", "Neo")
            self.assertNotIn("started", it)
            app.board_set(it["id"], "doing")
            self.assertIn("started", it)


class StudioCheckTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.script = Path(self.tmp.name) / "fake_studio.py"
        self.script.write_text(FAKE_STUDIO)

    def srv(self, mode):
        return {"command": sys.executable, "args": [str(self.script), mode]}

    async def test_studio_run_good(self):
        st, txt = await verify.studio_run(self.srv("good"), app.CHECK_CODE)
        self.assertEqual((st, txt), ("ok", "VILLAGE_CHECK PASS"))

    async def test_studio_run_without_run_tool_is_skipped(self):
        st, txt = await verify.studio_run(self.srv("norun"), app.CHECK_CODE)
        self.assertEqual(st, "skip")

    async def test_full_check_reports_each_step(self):
        items = []

        async def collect(it):
            items.append(it)

        cfg = {"mcp_servers": {"robloxstudio": self.srv("good")}}
        with patch.object(app, "CONFIG", cfg), \
             patch.object(app, "last_verify", {"items": [{"id": "mcp:robloxstudio", "status": "ok"}]}), \
             patch.object(app, "run_checks_now", AsyncMock(return_value="[rojo] OK\n\n[selene] OK\n\n[stylua] not installed (run `rokit install` in workspace/), skipped")), \
             patch.object(app, "logic_gate", AsyncMock(return_value="")):
            await app.studio_checks(collect)
        got = {i["id"]: i["status"] for i in items}
        self.assertEqual(got, {"studio_rw": "ok", "audit": "partial", "build": "partial", "logic": "ok"})
        audit = next(i for i in items if i["id"] == "audit")
        self.assertIn("lights: 50", audit["detail"])

    async def test_full_check_when_studio_does_not_answer(self):
        items = []

        async def collect(it):
            items.append(it)

        cfg = {"mcp_servers": {"robloxstudio": self.srv("off")}}
        with patch.object(app, "CONFIG", cfg), \
             patch.object(app, "last_verify", {"items": [{"id": "mcp:robloxstudio", "status": "ok"}]}), \
             patch.object(app, "run_checks_now", AsyncMock(return_value="[rojo] FAILED\nerror")), \
             patch.object(app, "logic_gate", AsyncMock(return_value="game_logic.luau: expected 10, got 0")):
            await app.studio_checks(collect)
        got = {i["id"]: i["status"] for i in items}
        self.assertEqual(got["studio_rw"], "fail")
        self.assertEqual(got["build"], "fail")
        self.assertEqual(got["logic"], "fail")

    async def test_full_check_needs_a_working_connection_first(self):
        items = []

        async def collect(it):
            items.append(it)

        with patch.object(app, "CONFIG", {"mcp_servers": {}}), patch.object(app, "last_verify", {"items": []}), \
             patch.object(app, "run_checks_now", AsyncMock(return_value="")), patch.object(app, "logic_gate", AsyncMock(return_value="")):
            await app.studio_checks(collect)
        self.assertEqual(items[0]["status"], "fail")
        self.assertIn("Fix that first", items[0]["detail"])


if __name__ == "__main__":
    unittest.main()
