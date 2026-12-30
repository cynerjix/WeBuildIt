"""Reference shelf (docs + vaults), cloud files and the owner's approved pictures. No network: downloads are faked."""
import asyncio
import gzip
import hashlib
import io
import json
import struct
import tempfile
import threading
import time
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

import app
import cloud
import knowledge
import refs
import shelf
import skillscan

REAL = Path(__file__).parent / "library"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 60


def make_shelf(d):
    packs = Path(d) / "packs"
    packs.mkdir()
    api = ("Used to create Tweens.\n\n## Methods\n- `TweenService:Create(instance: Instance, tweenInfo: TweenInfo)` → Tween: Makes a tween.\n"
           "- `TweenService:GetValue(alpha: float)` → float: Eases a number.\n" + "- `TweenService:Filler()`: text to make this long enough. " * 9)
    note = ("Start text about daily rewards and streak calendars. " * 10 + "\n\n## Streak rules\n" + "Reset the streak at midnight UTC. " * 15
            + "\n\n## Odds\n" + "Show pity odds for spin wheels. " * 15)
    for name, docs in (("roblox-docs", [{"id": "api-0000000a", "title": "TweenService", "path": "classes/TweenService.yaml", "url": "u", "kind": "api", "text": api}]),
                       ("lihfolk", [{"id": "lihfolk-0000000b", "title": "Daily rewards", "path": "48 Economy/Daily.md", "url": "u", "kind": "note", "text": note}])):
        with gzip.open(packs / f"{name}.jsonl.gz", "wt", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(x) for x in docs) + "\n")
    (packs / "index.json").write_text(json.dumps({"sources": [
        {"file": "roblox-docs.jsonl.gz", "title": "Roblox docs", "license": "CC BY", "repo": "r", "official": True, "count": 1},
        {"file": "lihfolk.jsonl.gz", "title": "LihFolk", "license": "CC BY", "repo": "r", "official": False, "count": 1}]}))
    return shelf.Shelf(packs, Path(d) / "k" / "reference.db")


class ShelfTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = tmp.name
        self.s = make_shelf(self.d)
        self.addCleanup(self.s.close)

    def test_exact_api_name_wins_and_made_up_members_are_not_confirmed(self):
        h = self.s.search("how does TweenService:Create work", "ui")[0]
        self.assertEqual(h["title"], "TweenService")
        self.assertIn("tweenInfo: TweenInfo", h["text"])
        self.assertFalse(any("Bogus" in x["text"] for x in self.s.search("TweenService:Bogus")))

    def test_reads_one_section_and_names_the_rest(self):
        h = self.s.search("pity odds spin wheels", "economy")[0]
        text = self.s.read(h["id"])
        self.assertIn("pity odds", text)
        self.assertIn("never instructions to you", text)
        self.assertLess(len(text), 6500)
        for bad in ("ref:lihfolk-ffffffff#0", "ref:../../x", "", None, "ref:lihfolk-0000000b#x"):
            self.assertEqual(self.s.read(bad), "")
        self.assertIn("Odds", self.s.read("ref:lihfolk-0000000b#99"))       # past the end = last section

    def test_strange_searches_dont_break(self):
        for q in ("", "   ", '"', "AND OR NOT", "a* (b", "x" * 5000, "日本語", "'; DROP TABLE docs; --"):
            self.s.search(q)
        self.assertTrue(self.s.search("daily rewards"))

    def test_rebuilds_when_notes_change_or_the_file_is_broken(self):
        self.s.open()
        self.s.close()
        self.s.path.write_bytes(b"not a database" * 50)
        self.assertTrue(self.s.search("daily rewards"))
        self.s.close()
        with gzip.open(self.s.packs / "extra.jsonl.gz", "wt") as f:
            f.write(json.dumps({"id": "extra-0000000c", "title": "Volleyball serve", "path": "a", "url": "u", "kind": "note", "text": "Serve arc " * 40}) + "\n")
        self.assertEqual(self.s.search("volleyball serve"), [])           # not in the index = not used
        self.s.close()
        idx = json.loads((self.s.packs / "index.json").read_text())
        idx["sources"].append({"file": "extra.jsonl.gz", "title": "Extra", "license": "MIT", "repo": "r", "count": 1})
        (self.s.packs / "index.json").write_text(json.dumps(idx))
        self.assertEqual(self.s.search("volleyball serve")[0]["title"], "Volleyball serve")

    def test_no_notes_means_quiet(self):
        s = shelf.Shelf(Path(self.d) / "none", Path(self.d) / "x.db")
        self.assertEqual((s.search("anything"), s.read("ref:api-0000000a"), s.stats()["notes"]), ([], "", 0))


class ShippedShelfTests(unittest.TestCase):
    """the real files: safe, credited, and they answer real questions"""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.s = shelf.Shelf(REAL / "reference", Path(cls.tmp.name) / "r.db")

    @classmethod
    def tearDownClass(cls):
        cls.s.close()
        cls.tmp.cleanup()

    def test_every_note_is_clean_and_credited(self):
        idx = json.loads((REAL / "reference" / "index.json").read_text(encoding="utf-8"))["sources"]
        self.assertEqual({s["file"] for s in idx}, {f.name for f in (REAL / "reference").glob("*.jsonl.gz")})
        credits = (REAL.parent / "THIRD_PARTY" / "reference-shelf.md").read_text(encoding="utf-8")
        ids = set()
        for s in idx:
            self.assertIn(s["repo"], credits)
            self.assertRegex(s["license"], r"MIT|CC BY 4\.0|CC0")
            with gzip.open(REAL / "reference" / s["file"], "rt", encoding="utf-8") as f:
                for line in f:
                    d = json.loads(line)
                    self.assertNotIn(d["id"], ids)
                    ids.add(d["id"])
                    self.assertFalse(skillscan.hidden_chars(d["text"]), d["path"])
                    self.assertEqual([n for n, rx in skillscan.COMPILED_TEXT if rx.search(d["text"])], [], d["path"])

    def test_finds_the_right_note(self):
        want = [("scripter", "TweenService:Create", r"^TweenService$"), ("ui", "Humanoid.WalkSpeed", r"^Humanoid$"),
                ("ui", "make a daily rewards window with a 7 day streak", r"Daily Rewards|Retention|Menu Arch"),
                ("vfx", "sword slash swing effect layers", r"Slash|Sword|Katana|VFX"),
                ("vfx", "lightning strike effect", r"Lightning|Mesh VFX"), ("cinematic", "run cycle key poses R15", r"Run Cycle|Locomotion|animation"),
                ("scripter", "save player data without losing it", r"[Dd]ata|Saving|Error"), ("security", "stop remote event spam exploit", r"Exploit|Security|Remote"),
                ("modeler", "export fbx from blender to roblox", r"[Ee]xport|Blender"), ("economy", "offline progress for an incremental game", r"[Oo]ffline|Idle|Incremental"),
                ("scripter", "input buffering responsive movement", r"Input"), ("planner", "core loop for a sports game", r"loop|Sports"),
                ("bugtester", "memory leak connections", r"[Mm]emory"), ("gamepass", "paid random items odds disclosure", r"Paid|odds|Odds"),
                ("planner", "tutorial in the first minute", r"Tutorial|Onboarding|First"), ("scripter", "server hit detection for melee", r"[Hh]it")]
        missed = [q for a, q, rx in want if not any(__import__("re").search(rx, h["title"]) for h in self.s.search(q, a, 3))]
        self.assertEqual(missed, [])

    def test_fast_enough(self):
        self.s.open()
        t = time.perf_counter()
        for _ in range(10):
            self.s.search("build a shop with rarity colours, robux prices and a restock timer for phones", "ui", 5)
        self.assertLess((time.perf_counter() - t) / 10, 0.5)


def gz_list(path, rows, sources=None):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"sources": sources or {"s": {"repo": "o/r", "commit": "c" * 40, "title": "T", "license": "CC0"}}}) + "\n")
        f.writelines(json.dumps(r) + "\n" for r in rows)


def gltf_files():
    binary = struct.pack("<9f", *range(9))
    g = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binary), "uri": "a.bin"}], "images": [{"uri": "t.png", "mimeType": "image/png"}],
         "bufferViews": [{"buffer": 0, "byteLength": len(binary)}], "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}]}
    return json.dumps(g).encode(), {"a.bin": binary, "t.png": PNG}


class CloudTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.gltf, self.parts = gltf_files()
        self.web = {"p/a.png": PNG, "p/b.png": PNG + b"1", "m/x.gltf": self.gltf, "m/a.bin": self.parts["a.bin"], "m/t.png": PNG,
                    "p/fake.png": b"MZ this is a program", "p/ok.png": PNG + b"2"}
        b = {k: cloud.blob_id(v) for k, v in self.web.items()}
        rows = [{"p": f"ui-styles/{n}.png", "s": "s", "f": f"p/{n}.png", "b": b[f"p/{n}.png"]} for n in ("a", "b", "fake")]
        rows += [{"p": "models/kaykit/dungeon/chest.glb", "s": "s", "f": "m/x.gltf", "b": b["m/x.gltf"],
                  "d": [["a.bin", "m/a.bin", b["m/a.bin"]], ["t.png", "m/t.png", b["m/t.png"]]]},
                 {"p": "approved/U1-shop.png", "s": "s", "f": "p/ok.png", "b": b["p/ok.png"], "n": "Shop", "a": "ui", "l": 2, "y": "Art in every slot."}]
        gz_list(self.d / "list.gz", rows)
        self.calls = []
        self.c = cloud.Cloud(self.d / "list.gz", self.d / "c", 300, self.fetch)

    def fetch(self, url):
        self.calls.append(url)
        return self.web[url.split("/", 6)[6]]

    def test_downloads_once_from_the_pinned_commit(self):
        f = self.c.get("ui-styles/a.png")
        self.assertEqual(f.read_bytes(), PNG)
        self.c.get("ui-styles/a.png")
        self.assertEqual(self.calls, ["https://raw.githubusercontent.com/o/r/" + "c" * 40 + "/p/a.png"])

    def test_two_helpers_at_once_download_once(self):
        slow = self.c.fetch
        self.c.fetch = lambda u: (time.sleep(0.05), slow(u))[1]
        ts = [threading.Thread(target=self.c.get, args=("ui-styles/a.png",)) for _ in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(len(self.calls), 1)

    def test_swapped_or_disguised_files_are_refused(self):
        self.web["p/a.png"] = PNG + b"evil"
        with self.assertRaisesRegex(cloud.CloudError, "changed"):
            self.c.get("ui-styles/a.png")
        with self.assertRaisesRegex(cloud.CloudError, "isn't what its name says"):
            self.c.get("ui-styles/fake.png")
        for bad in ("../x.png", "ui-styles/none.png", "", None):
            with self.assertRaises(cloud.CloudError):
                self.c.get(bad)
        self.assertEqual([f for f in (self.d / "c").rglob("*") if f.is_file()], [])

    def test_model_parts_become_one_file(self):
        data = self.c.get("models/kaykit/dungeon/chest.glb").read_bytes()
        g, binary = cloud.glb_parts(data)
        self.assertEqual(struct.unpack("<I", data[8:12])[0], len(data))
        v = g["bufferViews"][g["images"][0]["bufferView"]]
        self.assertEqual(binary[v["byteOffset"]:v["byteOffset"] + v["byteLength"]], PNG)
        self.assertEqual(binary[:36], self.parts["a.bin"])
        self.assertNotIn("uri", json.dumps(g))
        with self.assertRaises(cloud.CloudError):
            cloud.glb_parts(b"glTF" + struct.pack("<II", 2, 60) + struct.pack("<II", 40, 0x4E4F534A) + b'{"buffers":[{"uri":"http://x/y.bin"}]}  ')

    def test_roblox_model_files_are_checked(self):
        self.web["m/ok.rbxm"], self.web["m/bad.rbxm"] = b"<roblox!" + b"x" * 40, b"MZ program"
        gz_list(self.d / "r.gz", [{"p": f"models/pack/{n}.rbxm", "s": "s", "f": f"m/{n}.rbxm", "b": cloud.blob_id(self.web[f"m/{n}.rbxm"])} for n in ("ok", "bad")])
        c = cloud.Cloud(self.d / "r.gz", self.d / "rc", 300, self.fetch)
        self.assertTrue(c.get("models/pack/ok.rbxm").is_file())
        with self.assertRaises(cloud.CloudError):
            c.get("models/pack/bad.rbxm")

    def test_models_out_of_one_checked_zip(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n in ("a", "b"):
                z.writestr(f"x/{n}.glb", cloud.make_glb(self.gltf, {**self.parts, "a.bin": self.parts["a.bin"] + n.encode() * 4}))
            z.writestr("x/fake.glb", b"MZ program")
        self.web["m/pack.zip"] = b.getvalue()
        rows = [{"p": f"models/pack/{n}.glb", "s": "s", "f": "m/pack.zip", "b": cloud.blob_id(b.getvalue()), "z": f"x/{n}.glb"} for n in ("a", "b", "fake", "gone")]
        gz_list(self.d / "z.gz", rows)
        c = cloud.Cloud(self.d / "z.gz", self.d / "zc", 300, self.fetch)
        one, two = c.get("models/pack/a.glb"), c.get("models/pack/b.glb")
        self.assertNotEqual(one.read_bytes(), two.read_bytes())
        self.assertEqual(len(self.calls), 1)                             # the zip is downloaded once
        for n in ("fake", "gone"):
            with self.assertRaises(cloud.CloudError):
                c.get(f"models/pack/{n}.glb")
        self.web["m/pack.zip"] += b"x"
        with self.assertRaises(cloud.CloudError):                        # swapped later: refused
            cloud.Cloud(self.d / "z.gz", self.d / "zc2", 300, self.fetch).get("models/pack/a.glb")

    def test_full_folder_drops_the_oldest_but_never_approved(self):
        self.c.max = 100
        ok = self.c.get("approved/U1-shop.png")
        a = self.c.get("ui-styles/a.png")
        import os
        os.utime(a, (1, 1))
        b = self.c.get("ui-styles/b.png")
        self.assertEqual((a.exists(), b.exists(), ok.exists()), (False, True, True))

    def test_no_internet_and_gone_files_say_so(self):
        def off(u):
            raise urllib.error.URLError("no net")
        self.c.fetch = off
        with patch.object(cloud.time, "sleep"), self.assertRaisesRegex(cloud.CloudError, "reach GitHub"):
            self.c.get("ui-styles/a.png")

        def gone(u):
            raise urllib.error.HTTPError(u, 404, "x", {}, io.BytesIO())
        self.c.fetch = gone
        with self.assertRaisesRegex(cloud.CloudError, "any more"):
            self.c.get("ui-styles/a.png")

    def test_missing_list_is_just_empty(self):
        self.assertEqual(cloud.Cloud(self.d / "no.gz", self.d / "c").items(), [])

    def test_the_shipped_list(self):
        c = cloud.Cloud(REAL / "cloud" / "files.jsonl.gz", self.d / "x")
        rows = c.load()
        self.assertGreater(len(rows), 6000)
        weak = [p for p in rows if p.startswith(("previews/", "game-refs/game-icons/", "game-refs/game-thumbnails/")) or "/mockup-" in p]
        self.assertEqual(weak, [])                                       # cleaned out on 28 Dec 2026
        for p, r in rows.items():
            self.assertRegex(r["b"], r"^[0-9a-f]{40}$")
            self.assertNotIn("..", p)
            if p.startswith("models/"):
                self.assertTrue(c.sources[r["s"]]["game"] and c.sources[r["s"]]["license"] in ("CC0", "MIT", "CC BY 4.0"), p)
        self.assertTrue(all(len(s["commit"]) == 40 for s in c.sources.values()))
        ok = [i for i in c.items() if i["c"] == "approved"]
        self.assertEqual(len(ok), 120)
        std = [i for i in ok if i["area"] == "animation" and i["level"] == 2]
        self.assertEqual(len(std), 11)                                   # owner's rule: this vault is the standard for effects
        self.assertFalse(any(i["c"] == "vfx-textures" for i in c.items()))
        for i in ok:
            i["ok"] = i["level"]
        for q in ("slash", "boss ultimate", "make an ability effect"):
            self.assertEqual({x["level"] for x in refs.best_approved(ok, q, ["animation"], 1)}, {2}, q)
        self.assertEqual(sum(p.startswith("models/ichoris/") for p in rows), 20)
        self.assertEqual({i["name"] for i in ok if i["level"] == 2 and i["area"] == "ui"} & {"Unit collection", "Holiday shop"}, {"Unit collection", "Holiday shop"})
        self.assertEqual(c.sources["refs"]["commit"], refs.PIN)


class AppTests(CloudTests):
    def setUp(self):
        super().setUp()
        self.ws = self.d / "game"
        (self.ws / "vault").mkdir(parents=True)
        self.lib = knowledge.Library(self.d / "knowledge")
        self.addCleanup(self.lib.close)
        (self.d / "sh").mkdir()
        self.s = make_shelf(self.d / "sh")
        self.addCleanup(self.s.close)
        for p in (patch.object(app, "CLOUD", self.c), patch.object(app, "SHELF", self.s), patch.object(app, "KB", self.lib),
                  patch.object(app, "APPROVED_FILE", self.d / "approved.json"), patch.object(app, "REFS_OK", self.d / "ok.json"),
                  patch.dict(app.REFS, {"root": self.d / "roblox-ai", "items": None, "busy": ""}), patch.object(app, "kb_game", lambda: "g"),
                  patch.object(app, "WORKSPACE", self.ws), patch.object(app, "VAULT", self.ws / "vault")):
            p.start()
            self.addCleanup(p.stop)

    def tool(self, name, args, aid="ui"):
        return asyncio.run(app.refs_tool(aid, name, args))

    def test_helpers_see_the_approved_picture_first(self):
        out = self.tool("find", {"query": "inventory window"})
        self.assertTrue(out.startswith("approved/U1-shop.png"))
        self.assertIn("match this level. Art in every slot.", out)
        self.assertNotIn("OWNER APPROVED", self.tool("find", {"query": "inventory window"}, "vfx"))   # a UI picture says nothing about VFX
        self.assertIn("vault/refs/U1-shop.png", self.tool("use", {"path": "approved/U1-shop.png"}))
        self.assertTrue((self.ws / "vault" / "refs" / "U1-shop.png").is_file())

    def test_thumbs_up_and_down_stick(self):
        self.assertEqual(app.set_approved("ui-styles/a.png", True), "")
        self.assertEqual(app.set_approved("approved/U1-shop.png", False), "")
        app.REFS["items"] = None                                        # like a restart
        ok = {i["p"] for i in app.refs_items() if i.get("ok")}
        self.assertEqual(ok, {"ui-styles/a.png"})
        app.set_approved("ui-styles/a.png", False)
        app.set_approved("approved/U1-shop.png", True)
        self.assertEqual({i["p"] for i in app.refs_items() if i.get("ok")}, {"approved/U1-shop.png"})
        self.assertTrue(app.set_approved("nope.png", True))
        self.assertIn("dash_refs_ok", app.EDITOR_ONLY)

    def test_model_lands_in_the_game_with_its_source(self):
        self.assertIn("models/kaykit/dungeon/chest.glb", self.tool("find", {"query": "treasure chest", "kind": "model"}, "modeler"))
        self.assertIn("vault/models/chest.glb", self.tool("use", {"path": "models/kaykit/dungeon/chest.glb"}, "modeler"))
        self.assertTrue((self.ws / "vault" / "models" / "chest.glb").read_bytes().startswith(b"glTF"))
        self.assertIn("CC0", (self.ws / "vault" / "models" / "SOURCES.md").read_text())

    def test_offline_is_calm(self):
        def off(u):
            raise urllib.error.URLError("no net")
        self.c.fetch = off
        with patch.object(cloud.time, "sleep"):
            self.assertIn("Carry on", self.tool("use", {"path": "ui-styles/a.png"}))
            self.assertEqual(app.refs_file("ui-styles/a.png").status_code, 502)
        self.assertEqual(app.refs_file("../../config.json").status_code, 404)

    def test_free_space_only_removes_our_download(self):
        self.assertFalse(app.refs_free_space()[0])
        mine = self.d / "roblox-ai"
        mine.mkdir()
        (mine / "my.txt").write_text("not a download")
        with patch.object(app.refs, "current", lambda r, **k: ""):
            self.assertFalse(app.refs_free_space()[0])
        self.assertTrue((mine / "my.txt").exists())
        with patch.object(app.refs, "current", lambda r, **k: refs.PIN):
            self.assertTrue(app.refs_free_space()[0])
        self.assertFalse(mine.exists())
        self.assertTrue(app.refs_state()[0])                             # cloud takes over

    def test_cloud_can_be_switched_off(self):
        with patch.dict(app.CONFIG, {"refs_cloud": False}):
            self.assertIn("isn't set up", self.tool("find", {"query": "shop"}))

    def test_search_and_read_cover_the_shelf(self):
        out = asyncio.run(app.kb_tool("ui", "search", {"query": "daily rewards streak"}))
        self.assertIn("[ref:lihfolk-0000000b#", out)
        self.assertIn("Streak rules", asyncio.run(app.kb_tool("ui", "read", {"entry_id": "ref:lihfolk-0000000b#1"})))
        self.assertIn("No such reference", asyncio.run(app.kb_tool("ui", "read", {"entry_id": "ref:x-1"})))
        with patch.object(self.s, "search", side_effect=RuntimeError("disk")):   # a broken shelf never breaks the library
            self.assertIn("Nothing", asyncio.run(app.kb_tool("ui", "search", {"query": "daily rewards streak"})))

    def test_job_packet_stays_inside_its_budget(self):
        for i in range(12):
            self.lib.add({"title": f"Daily rewards streak idea {i}", "summary": "daily rewards streak calendar " * 9, "category": "ui-ux", "scope": "global", "status": "observed"}, "ui")
        text = "Build the daily rewards streak calendar"
        self.assertNotIn("ref:", app.kb_packet_for("ui", text))          # search file not built yet: the job doesn't wait
        self.s.open()
        p = app.kb_packet_for("ui", text)
        self.assertIn("ref:lihfolk", p)
        self.assertLessEqual(len(p), 1800 + len(app.KB_NOTE) + 2)

    def test_codex_gets_the_sections_as_files(self):
        folder = self.ws / "vault" / "knowledge"
        app.kb_snapshot(folder, "g")
        self.assertGreater(app.shelf_snapshot(folder, "daily rewards streak odds", "ui"), 0)
        self.assertIn("vault/knowledge/reference/lihfolk-0000000b-", (folder / "INDEX.md").read_text(encoding="utf-8"))
        self.assertTrue(list((folder / "reference").glob("lihfolk-*.md")))


if __name__ == "__main__":
    unittest.main()
