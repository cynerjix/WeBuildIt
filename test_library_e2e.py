"""P4 end-to-end: the real FastAPI app + real WebSocket + a temp library. No AI is ever called
(run_agent is replaced by a recorder, so we can also prove ordinary reading starts zero model calls)."""
import io
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import knowledge as K


def recv_until(ws, kind, limit=400):
    for _ in range(limit):
        m = ws.receive_json()
        if m.get("type") == kind:
            return m
    raise AssertionError(f"never got {kind}")


class LibraryE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / "knowledge"
        self.lib = K.Library(self.folder)
        self.game = {"slug": "fishing"}
        self.ai_calls = []

        async def fake_run_agent(aid, text, **kw):
            self.ai_calls.append((aid, text))
        for p in (patch.multiple(app, KB=self.lib, kb_game=lambda: self.game["slug"], run_agent=fake_run_agent),
                  patch.dict(app.CONFIG, {"verify_on_start": False, "update_check": False})):
            p.start()
            self.addCleanup(p.stop)

    def client(self):
        return TestClient(app.app)

    def test_full_library_flow(self):
        with self.client() as c, c.websocket_connect("/ws") as ws:
            ws.send_json({"type": "hello", "name": "Neo", "color": "#3b82f6"})
            # 1. add a reusable mechanic by hand, plus one game-only note
            ws.send_json({"type": "kb_add", "entry": {"title": "Weighted rarity roll", "summary": "server rolls rarity by weight with a pity timer",
                                                     "category": "rng", "kind": "mechanic", "scope": "global", "status": "observed",
                                                     "sources": [{"title": "test", "url": "https://example.com/rng"}]}})
            ws.send_json({"type": "kb_add", "entry": {"title": "Bass sells for 10", "summary": "fish price", "category": "economy", "scope": "game"}})
            time.sleep(0.2)
            ws.send_json({"type": "kb_search", "req": 1, "query": "rarity"})
            res = recv_until(ws, "kb_results")
            self.assertEqual(res["items"][0]["title"], "Weighted rarity roll")
            eid = res["items"][0]["id"]
            # 2. books, graph, open entry: reading costs no AI
            ws.send_json({"type": "kb_books"})
            books = recv_until(ws, "kb_books")
            self.assertGreaterEqual(books["stats"]["entries"], 2)
            ws.send_json({"type": "kb_graph"})
            g = recv_until(ws, "kb_graph")
            self.assertIn(eid, [n["id"] for n in g["nodes"]])
            ws.send_json({"type": "kb_get", "id": eid})
            self.assertEqual(recv_until(ws, "kb_entry")["entry"]["id"], eid)
            ws.send_json({"type": "kb_analytics"})
            an = recv_until(ws, "kb_analytics")
            self.assertIn("retrieval", an)
            self.assertEqual(self.ai_calls, [])
            # 3. stale edits are refused (revision check), good ones go through
            ws.send_json({"type": "kb_update", "id": eid, "changes": {"title": "Weighted rarity roll v2"}, "expected_rev": 99})
            time.sleep(0.2)
            self.assertEqual(self.lib.get(eid)["title"], "Weighted rarity roll")
            ws.send_json({"type": "kb_update", "id": eid, "changes": {"title": "Weighted rarity roll v2"}, "expected_rev": 1})
            time.sleep(0.2)
            self.assertEqual(self.lib.get(eid)["title"], "Weighted rarity roll v2")
            # 4. other game: the reusable mechanic is there, the fishing note is not
            self.game["slug"] = "dungeon"
            ws.send_json({"type": "kb_search", "req": 2, "query": ""})
            ws.send_json({"type": "kb_search", "req": 3, "query": "bass"})
            self.assertEqual(recv_until(ws, "kb_results")["req"], 2)
            self.assertEqual(recv_until(ws, "kb_results")["items"], [])
            self.assertEqual(self.lib.search("rarity", game="dungeon")[0]["id"], eid)
            # 5. apply the mechanic: goes to the Planner as a plan request, nothing is built directly
            ws.send_json({"type": "kb_apply", "id": eid, "note": "use for loot chests"})
            time.sleep(0.3)
            self.assertEqual([a for a, _ in self.ai_calls], ["planner"])
            self.assertIn("record_application", self.ai_calls[0][1])
            # 6. tidy with nothing to tidy = no AI
            self.ai_calls.clear()
            ws.send_json({"type": "kb_tidy"})
            t = recv_until(ws, "kb_tidy")
            self.assertTrue(t["ran"] or t["found"])
            # 7. backup, export
            ws.send_json({"type": "kb_backup"})
            time.sleep(0.4)
            self.assertTrue(list((self.folder / "backups").glob("library-*.db")))
            z = c.get("/knowledge/export.zip")
            self.assertEqual(z.status_code, 200)
            names = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
            self.assertIn("library.json", names)
        # 8. "restart": a brand-new Library on the same folder still has everything
        again = K.Library(self.folder)
        self.assertEqual(again.get(eid, game="dungeon")["title"], "Weighted rarity roll v2")
        self.assertTrue(again.search("bass", game="fishing"))

    def test_viewer_cannot_change_the_library(self):
        with patch.multiple(app, PASSWORD="pw", VIEWER_PASSWORD="look", TOKEN="tok-e", VIEW_TOKEN="tok-v"):
            with self.client() as c:
                c.cookies.set("village", "tok-v")
                with c.websocket_connect("/ws") as ws:
                    ws.send_json({"type": "kb_add", "entry": {"title": "Sneaky", "summary": "x", "category": "rng"}})
                    note = recv_until(ws, "note")
                    self.assertIn("View only", note["text"])
                    ws.send_json({"type": "kb_tidy"})
                    recv_until(ws, "note")
                    ws.send_json({"type": "kb_search", "req": 1, "query": "Sneaky"})
                    self.assertEqual(recv_until(ws, "kb_results")["items"], [])   # viewers can still read
        self.assertEqual(self.ai_calls, [])


class TidyTests(unittest.IsolatedAsyncioTestCase):
    async def test_tidy_skips_ai_when_clean_and_runs_librarian_when_needed(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        lib = K.Library(Path(tmp.name) / "k")
        calls = []

        async def fake(aid, text, **kw):
            calls.append(aid)
        with patch.multiple(app, KB=lib, kb_game=lambda: "g", run_agent=fake):
            r = await app.kb_tidy()
            self.assertFalse(r["ran"])
            lib.add({"title": "Pity timer", "summary": "a", "category": "rng", "status": "observed"}, "scout")
            lib.add({"title": "Pity  timer!", "summary": "b", "category": "rng", "status": "observed"}, "economy")
            r = await app.kb_tidy()
            import asyncio
            await asyncio.sleep(0.05)
            self.assertTrue(r["ran"])
            self.assertEqual(calls, ["librarian"])
            self.assertTrue(r["found"]["duplicates"])


if __name__ == "__main__":
    unittest.main()
