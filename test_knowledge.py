import time
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

import knowledge as K


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")

    def tearDown(self):
        self.lib.close()
        self.tmp.cleanup()

    def add(self, **kw):
        d = {"title": "Weighted rarity roll", "summary": "Pick a rarity by weight on the server.",
             "body": "Sum weights, roll 0..total, walk the table.", "category": "rng", "status": "inferred"}
        d.update(kw)
        return self.lib.add(d, kw.pop("actor", "scout"), game=kw.get("_game", ""))

    def test_seeded_category_books(self):
        ids = {b["id"] for b in self.lib.books()}
        self.assertIn("cat-rng", ids)
        self.assertIn("cat-preferences", ids)
        self.assertEqual(len([b for b in self.lib.books() if b["kind"] == "category"]), len(K.CATEGORIES))

    def test_add_search_read(self):
        e, created = self.add()
        self.assertTrue(created)
        hits = self.lib.search("rarity weight")
        self.assertEqual(hits[0]["id"], e["id"])
        self.assertNotIn("body", hits[0])            # search stays light
        full = self.lib.get(e["id"])
        self.assertIn("walk the table", full["body"])
        self.assertEqual(full["revisions"][0]["rev"], 1)

    def test_exact_duplicate_is_not_added_twice(self):
        a, c1 = self.add()
        b, c2 = self.add()
        self.assertEqual(a["id"], b["id"])
        self.assertFalse(c2)

    def test_game_scope_isolated(self):
        e, _ = self.lib.add({"title": "Fish shop prices", "summary": "Bass 10c", "category": "economy", "scope": "game"},
                            "economy", game="fishing")
        self.assertEqual(len(self.lib.search("fish", game="fishing")), 1)
        self.assertEqual(self.lib.search("fish", game="dungeon"), [])
        self.assertIsNone(self.lib.get(e["id"], game="dungeon"))
        with self.assertRaises(K.KnowledgeError):
            self.lib.update(e["id"], {"title": "x"}, "economy", game="dungeon")

    def test_graph_respects_game_scope_and_links(self):
        g1, _ = self.lib.add({"title": "Fish shop prices", "summary": "Bass 10c", "category": "economy", "scope": "game"}, "economy", game="fishing")
        a, _ = self.add()
        b, _ = self.lib.add({"title": "Pity timer", "summary": "Guaranteed rare after 40", "category": "mechanics"}, "scout")
        self.lib.link(a["id"], b["id"], "scout")
        self.lib.link(a["id"], g1["id"], "economy", game="fishing")
        other = self.lib.graph(game="dungeon")
        ids = {n["id"] for n in other["nodes"]}
        self.assertNotIn(g1["id"], ids)
        self.assertEqual({frozenset((l["a"], l["b"])) for l in other["links"]}, {frozenset((a["id"], b["id"]))})   # hidden end = dropped
        self.assertIn(g1["id"], {n["id"] for n in self.lib.graph(game="fishing")["nodes"]})

    def test_global_visible_everywhere(self):
        e, _ = self.add()
        for g in ("", "fishing", "dungeon"):
            self.assertEqual(self.lib.search("rarity", game=g)[0]["id"], e["id"])

    def test_secrets_refused(self):
        with self.assertRaises(K.KnowledgeError):
            self.add(title="key", body="token github_pat_" + "A" * 40)
        with self.assertRaises(K.KnowledgeError):
            self.add(title="pw", body="password: hunter2")

    def test_bad_values_refused(self):
        for bad in ({"category": "nope"}, {"scope": "everyone"}, {"status": "true"}, {"title": ""}):
            with self.assertRaises(K.KnowledgeError):
                self.add(**bad)
        with self.assertRaises(K.KnowledgeError):
            self.lib.add({"title": "x", "category": "rng", "scope": "game"}, "a", game="")

    def test_revisions_and_stale_write_check(self):
        e, _ = self.add()
        e2 = self.lib.update(e["id"], {"status": "tested_sim", "sources": [{"url": "https://x"}]}, "scripter", expected_rev=1)
        self.assertEqual(e2["rev"], 2)
        with self.assertRaises(K.KnowledgeError):
            self.lib.update(e["id"], {"status": "observed"}, "critic", expected_rev=1)
        self.lib.update(e["id"], {"sources": [{"url": "https://y", "note": "disagrees"}]}, "critic")
        self.assertEqual(len(self.lib.get(e["id"])["sources"]), 2)   # contradicting evidence kept
        back = self.lib.restore_revision(e["id"], 1, "user")
        self.assertEqual(back["status"], "inferred")

    def test_soft_delete_and_restore(self):
        e, _ = self.add()
        self.lib.delete(e["id"], "user")
        self.assertIsNone(self.lib.get(e["id"]))
        self.assertEqual(self.lib.search("rarity"), [])
        self.lib.restore_revision(e["id"], 1, "user")
        self.assertIsNotNone(self.lib.get(e["id"]))

    def test_links_favorites_usage(self):
        a, _ = self.add()
        b, _ = self.add(title="Pity timer", summary="Guarantee after N misses", body="count misses")
        self.lib.link(a["id"], b["id"], "librarian")
        self.assertEqual(self.lib.get(a["id"])["links"][0]["other"], b["id"])
        self.lib.favorite(a["id"])
        self.assertEqual([x["id"] for x in self.lib.search(favorites=True)], [a["id"]])
        self.lib.record_use(a["id"], "applied", "fishing", "scripter", "T9", "fish rarity")
        self.assertEqual(self.lib.get(a["id"])["usage"][0]["kind"], "applied")

    def test_packet_is_small_ranked_and_game_safe(self):
        self.add()
        self.lib.add({"title": "Secret dungeon loot table", "summary": "only dungeon", "category": "rng", "scope": "game"},
                     "economy", game="dungeon")
        self.lib.add({"title": "Likes rare-item reveals", "summary": "user likes big rare reveals", "scope": "preference",
                      "category": "preferences"}, "user")
        text, ids = self.lib.packet("make the fish rarity roll with weights", "scripter", game="fishing")
        self.assertIn("Weighted rarity roll", text)
        self.assertNotIn("dungeon", text)
        self.assertIn("rare reveals", text)
        self.assertLessEqual(len(text), 1800)
        self.assertEqual(self.lib.stats()["retrievals"], len(ids))

    def test_concurrent_adds(self):
        def worker(n):
            for i in range(20):
                self.lib.add({"title": f"note {n}-{i}", "summary": "x", "category": "testing"}, f"a{n}")
        ts = [threading.Thread(target=worker, args=(n,)) for n in range(5)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(self.lib.stats()["entries"], 100)

    def test_backup_export_restore_roundtrip(self):
        e, _ = self.add()
        self.lib.backup()
        z = Path(self.tmp.name) / "export.zip"
        self.lib.export_zip(z)
        with zipfile.ZipFile(z) as f:
            dump = json.loads(f.read("library.json"))
            self.assertIn("books/cat-rng.md", f.namelist())
        self.lib.delete(e["id"], "user")
        self.lib.restore_json(dump)
        self.assertIsNotNone(self.lib.get(e["id"]))
        self.assertEqual(self.lib.search("rarity")[0]["id"], e["id"])   # search index rebuilt
        backups = sorted((Path(self.tmp.name) / "knowledge" / "backups").glob("*.db"))
        self.assertGreaterEqual(len(backups), 2)
        self.lib.restore_backup(backups[0])
        with self.assertRaises(K.KnowledgeError):
            self.lib.restore_backup(Path(self.tmp.name) / "export.zip")

    def test_persists_across_reopen(self):
        e, _ = self.add()
        self.lib.close()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")
        self.assertEqual(self.lib.get(e["id"])["title"], "Weighted rarity roll")

    def test_import_is_idempotent_and_keeps_original(self):
        md = Path(self.tmp.name) / "evidence.md"
        md.write_text("# Pet Sim evidence\nEggs cost 100 coins (observed).")
        a, c1 = self.lib.import_markdown(md, "petgame", "user")
        b, c2 = self.lib.import_markdown(md, "petgame", "user")
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(a, b)
        self.assertTrue(md.read_text().startswith("# Pet Sim"))
        self.assertEqual(self.lib.search("eggs", game="other"), [])     # game-scoped import

    def test_duplicates_merge(self):
        a, _ = self.add(title="Daily reward streak", body="v1", category="retention")
        b, _ = self.add(title="Daily Reward Streak!", body="v2 with grace day", category="retention")
        groups = self.lib.find_duplicates()
        self.assertEqual(len(groups), 1)
        self.lib.merge(a["id"], b["id"], "librarian")
        self.assertIn("grace day", self.lib.get(a["id"])["body"])
        self.assertIsNone(self.lib.get(b["id"]))

    def test_like_fallback_search(self):
        self.lib.fts = False
        e, _ = self.add(title="Server authoritative rolls", body="never trust the client")
        self.assertEqual(self.lib.search("authoritative")[0]["id"], e["id"])


if __name__ == "__main__":
    unittest.main()


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")

    def tearDown(self):
        self.lib.db.close()
        self.tmp.cleanup()

    def test_damaged_backup_is_refused_and_library_untouched(self):
        e, _ = self.lib.add({"title": "Keep me", "summary": "x", "category": "rng"}, "scout")
        bad = self.lib.folder / "backups" / "library-20000101-000000.db"
        bad.parent.mkdir(exist_ok=True)
        bad.write_bytes(b"not a database at all" * 50)
        with self.assertRaises(K.KnowledgeError):
            self.lib.restore_backup(bad)
        self.assertEqual(self.lib.get(e["id"])["title"], "Keep me")

    def test_backups_pass_integrity_check_and_rotate(self):
        self.lib.add({"title": "A", "summary": "x", "category": "rng"}, "scout")
        outs = [self.lib.backup(keep=2) for _ in range(3)]
        left = sorted((self.lib.folder / "backups").glob("library-*.db"))
        self.assertEqual(len(left), 2)
        self.assertTrue(all(K.Library.check_file(f) for f in left))
        self.assertIn(outs[-1], left)

    def test_reconcile_and_analytics(self):
        a, _ = self.lib.add({"title": "Pity timer", "summary": "a", "category": "rng", "status": "observed",
                             "sources": [{"url": "https://example.com"}]}, "scout")
        b, _ = self.lib.add({"title": "Pity timer!", "summary": "b", "category": "rng", "status": "inferred"}, "economy")
        c, _ = self.lib.add({"title": "No luck boosts", "summary": "c", "category": "rng", "status": "observed"}, "critic")
        self.lib.link(a["id"], c["id"], "critic", kind="contradicts")
        r = self.lib.reconcile()
        self.assertEqual({x["id"] for x in r["duplicates"][0]}, {a["id"], b["id"]})
        self.assertEqual(r["contradictions"][0]["a"], a["id"])
        self.assertEqual([x["id"] for x in r["unsourced"]], [c["id"]])
        self.lib.packet("pity timer for eggs", "scripter")
        an = self.lib.analytics()
        self.assertEqual(an["by_category"][0], {"category": "rng", "n": 3})
        self.assertTrue(any(x["agent"] == "scripter" for x in an["readers"]))
        self.assertGreater(an["db_bytes"], 0)

    def test_large_library_search_stays_bounded(self):
        for i in range(600):
            self.lib.add({"title": f"Idea {i} rarity", "summary": f"note {i}", "category": "rng"}, "scout")
        t = time.perf_counter()
        hits = self.lib.search("rarity", limit=40)
        self.assertEqual(len(hits), 40)
        self.assertLess(time.perf_counter() - t, 1.0)
        text, ids = self.lib.packet("rarity", "scripter", budget_chars=800)
        self.assertLessEqual(len(text), 800)


class SeedPackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = K.Library(Path(self.tmp.name) / "knowledge")

    def tearDown(self):
        self.lib.db.close()
        self.tmp.cleanup()

    def test_every_shipped_pack_is_sourced_and_its_links_resolve(self):
        import json
        packs = {f.stem: json.loads(f.read_text(encoding="utf-8"))
                 for f in sorted((Path(__file__).parent / "library/knowledge-seed").glob("*.json"))}
        self.assertIn("ai-hits-2026-12", packs)
        self.assertTrue({"roblox-dev-2026-12", "blender-roblox-2026-12", "figma-roblox-2026-12", "game-design-2026-12"} <= set(packs))
        order, left = [], sorted(packs.values(), key=lambda p: p["id"])
        while left:                      # every pack after the packs it requires
            ready = [p for p in left if all(r in {o["id"] for o in order} for r in p.get("requires", []))]
            self.assertTrue(ready, "circular requires")
            order += ready
            left = [p for p in left if p not in ready]
        for pack in order:
            for need in pack.get("requires", []):
                self.assertIn(need, packs, pack["id"])
            self.lib.seed(pack)
            keys = {e["key"] for e in pack["entries"]}
            for e in pack["entries"]:
                self.assertTrue(e["sources"], e["key"])
                self.assertIn(e["status"], ("observed", "inferred"), e["key"])
                self.assertIn(e["category"], K.CATEGORY_IDS, e["key"])
            for a, b, _ in pack.get("links", []):
                for k in (a, b):
                    if ":" in k:
                        other, key = k.split(":", 1)
                        self.assertIn(key, {e["key"] for e in packs[other]["entries"]}, k)
                    else:
                        self.assertIn(k, keys, k)

    def test_cross_pack_links_land_in_the_library(self):
        import json
        base = Path(__file__).parent / "library/knowledge-seed"
        self.lib.seed(json.loads((base / "frontpage-2026-11.json").read_text(encoding="utf-8")))
        self.lib.seed(json.loads((base / "ai-hits-2026-12.json").read_text(encoding="utf-8")))
        loop = self.lib.search("break steal run home pen income blueprint", limit=5)[0]
        others = {l["title"] for l in self.lib.get(loop["id"])["links"]}
        self.assertTrue(any("carry" in t.lower() or "steal" in t.lower() for t in others), others)
        self.assertGreaterEqual(len(others), 4)

    def test_shipped_frontpage_pack_loads_idempotently_and_respects_deletes(self):
        import json
        pack = json.loads((Path(__file__).parent / "library/knowledge-seed/frontpage-2026-11.json").read_text(encoding="utf-8"))
        added, updated, skipped = self.lib.seed(pack)
        self.assertEqual((added, updated), (len(pack["entries"]), 0))
        self.assertEqual(self.lib.seed(pack), (0, 0, len(pack["entries"])))
        for e in self.lib.search("", limit=200):       # every page has sources and an honest status
            full = self.lib.get(e["id"])
            self.assertTrue(full["sources"], full["title"])
            self.assertIn(full["status"], ("observed", "inferred"))
        facts = self.lib.search("Steal An Egg how it plays", limit=5)[0]
        self.assertEqual(self.lib.get(facts["id"])["status"], "observed")
        mech = [e for e in self.lib.search("", limit=200) if e["kind"] == "mechanic"]
        self.assertGreaterEqual(len(mech), 15)
        self.assertTrue(self.lib.graph()["links"])
        self.lib.delete(facts["id"], "user:Neo")
        pack["entries"][[x["key"] for x in pack["entries"]].index("steal-an-egg-facts")]["body"] += " (edited)"
        self.lib.seed(pack)
        self.assertIsNone(self.lib.get(facts["id"]))   # you deleted it: a newer pack doesn't bring it back
