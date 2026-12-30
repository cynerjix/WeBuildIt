"""Create studio + Liveops: briefs, results capture, change rounds, add to game, the generated event schedule."""
import asyncio
import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app
import create as createmod


class CreateModuleTests(unittest.TestCase):
    def test_validation_and_defaults(self):
        with self.assertRaises(ValueError):
            createmod.new_creation("music", "x")
        with self.assertRaises(ValueError):
            createmod.new_creation("vfx", "   ")
        c = createmod.new_creation("promos", "lava parkour", opts={"style": "nope", "format": "square", "evil": "x"})
        self.assertEqual((c["opts"]["style"], c["opts"]["format"], c["opts"]["length"]), ("hype", "vertical", "30"))
        self.assertNotIn("evil", c["opts"])
        self.assertEqual(c["helper"], "cinematic")

    def test_briefs_per_kind(self):
        folder = Path("/tmp/x")
        v = createmod.new_creation("vfx", "black hole aura")
        self.assertIn("ParticleEmitters", createmod.brief(v, folder))
        self.assertIn(f"Create_{v['id']}", createmod.brief(v, folder))
        t = createmod.new_creation("thumbnails", "kid surfing a tsunami", opts={"words": "1 IN 10,000"})
        self.assertIn("1 IN 10,000", createmod.brief(t, folder))
        p = createmod.new_creation("promos", "turkey toss", opts={"style": "rarity", "format": "wide", "length": "15"})
        b = createmod.brief(p, folder)
        self.assertIn("Rarity ladder", b)
        self.assertIn("16:9", b)
        self.assertIn("records the final clip", b)
        self.assertIn("back for changes: make it red", createmod.brief(v, folder, change="make it red"))
        self.assertIn("request_asset", createmod.add_text(t))


class AttachmentTests(unittest.TestCase):
    def test_clean_refs_keeps_only_upload_paths(self):
        refs = createmod.clean_refs([
            {"kind": "image", "path": "vault/uploads/ref.png", "url": "/files/uploads/ref.png"},
            {"kind": "video", "path": "vault/uploads/clip.mp4", "frames": ["vault/uploads/clip_sheet.jpg", "../app.py"]},
            {"kind": "image", "path": "../../config.json"},
            {"kind": "image", "path": "vault/uploads/../../config.json"},
            {"kind": "image", "path": "src/server/Main.server.luau"},
            "not a dict"])
        self.assertEqual([r["path"] for r in refs], ["vault/uploads/ref.png", "vault/uploads/clip.mp4"])
        self.assertEqual(refs[1]["frames"], ["vault/uploads/clip_sheet.jpg"])
        self.assertEqual(len(createmod.clean_refs([{"path": f"vault/uploads/{i}.png"} for i in range(20)])), 8)

    def test_brief_lists_local_paths_to_open(self):
        c = createmod.new_creation("assets", "a castle", refs=[{"kind": "image", "path": "vault/uploads/castle.png"},
                                                              {"kind": "video", "path": "vault/uploads/tour.mp4", "frames": ["vault/uploads/tour_sheet.jpg"]}])
        b = createmod.brief(c, Path("/tmp/x"))
        self.assertIn("Open each one with Read", b)
        self.assertIn("- image vault/uploads/castle.png", b)
        self.assertIn("- video vault/uploads/tour.mp4 -> frames (contact sheet first): vault/uploads/tour_sheet.jpg", b)
        ch = createmod.brief(c, Path("/tmp/x"), change="smaller towers", change_refs=[{"kind": "image", "path": "vault/uploads/mark.png"}])
        self.assertIn("- image vault/uploads/mark.png", ch)


class CreateFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(app.ROOT / "game-template", root / "workspace")
        self.saved = {k: getattr(app, k) for k in ("WORKSPACE", "VAULT", "BOARD_FILE", "STATE_FILE", "ASSET_FILE", "ASSET_LUAU", "UPLOADS",
                                                    "SCREENS", "PLAN_FILE", "AUDIT_FILE", "ENGINE_FILE", "QUICK_FILE", "PREVIEWS",
                                                    "CREATE_DIR", "CREATE_FILE", "EVENTS_FILE", "board", "plan", "assets", "engines")}
        self.addCleanup(self.restore)
        p = patch.multiple(app, ROOT=root, GAMES_FILE=root / "games.json", emit=AsyncMock(), run_agent=AsyncMock(return_value="ok"))
        p.start()
        self.addCleanup(p.stop)
        app.apply_game_paths("main")
        app.reload_game_state()

    def restore(self):
        for k, v in self.saved.items():
            setattr(app, k, v)
        app.reload_game_state()

    async def test_screenshots_become_results_and_finish_marks_ready(self):
        c = createmod.new_creation("vfx", "ice slam")
        app.creations.append(c)
        await app.start_creation(c, "brief", "Neo")
        self.assertEqual(c["status"], "making")
        app.stats["vfx"]["task_id"] = c["task_id"]
        await app.note_output("vfx", "/files/screens/vfx-1.png")
        await app.note_output("vfx", "/files/screens/vfx-1.png")   # no duplicates
        (app.CREATE_DIR / c["id"] / "notes.md").write_text("trigger with Effects.IceSlam()")
        app.board_set(c["task_id"], "done", "made it")
        await asyncio.sleep(0)
        urls = [o["url"] for o in c["outputs"]]
        self.assertEqual(urls, ["/files/screens/vfx-1.png", f"/files/create/{c['id']}/notes.md"])
        self.assertEqual(c["status"], "ready")
        app.stats["vfx"]["task_id"] = ""
        saved = json.loads(app.CREATE_FILE.read_text())
        self.assertEqual(saved[0]["status"], "ready")

    async def test_only_real_uploads_reach_the_helper(self):
        (app.UPLOADS / "ref.png").write_bytes(b"png")
        refs = app.real_refs([{"kind": "image", "path": "vault/uploads/ref.png", "url": "/files/uploads/ref.png"},
                              {"kind": "image", "path": "vault/uploads/missing.png"}])
        self.assertEqual([r["path"] for r in refs], ["vault/uploads/ref.png"])

    async def test_failed_job_marks_failed(self):
        c = createmod.new_creation("assets", "oak tree")
        app.creations.append(c)
        await app.start_creation(c, "brief", "Neo")
        app.board_set(c["task_id"], "blocked", "Studio not connected")
        self.assertEqual(c["status"], "failed")

    async def test_files_route_serves_create_outputs_only_inside_folder(self):
        (app.CREATE_DIR / "C1").mkdir(parents=True, exist_ok=True)
        (app.CREATE_DIR / "C1" / "script.md").write_text("hook")
        client = TestClient(app.app)
        self.assertEqual(client.get("/files/create/C1/script.md").text, "hook")
        self.assertEqual(client.get("/files/create/../plan.json").status_code, 404)


    async def test_spec_method_waits_for_reference_approval(self):
        c = createmod.new_creation("assets", "turkey rail gun")
        self.assertEqual((c["flow"], c["stage"], c["helper"]), ("spec", "refs", "artist"))
        app.creations.append(c)
        await app.start_creation(c, createmod.stage_brief(c, "refs"), "Neo")
        refs = app.CREATE_DIR / c["id"] / "refs"
        refs.mkdir(parents=True)
        for v in ("hero", "turnaround", "exploded"):
            (refs / f"{v}.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        app.board_set(c["task_id"], "done", "drew them")
        await asyncio.sleep(0)
        self.assertEqual(c["status"], "approve")          # nothing is specced or built until the user approves
        self.assertEqual(set(c["ref_imgs"]), {"hero", "turnaround", "exploded"})
        self.assertEqual(c["outputs"], [])
        # the user approves -> spec (Artist) -> model (Modeler)
        c["stage"], c["helper"] = "spec", "artist"
        await app.start_creation(c, createmod.stage_brief(c, "spec"), "Neo")
        self.assertIn("trust the hero", createmod.stage_brief(c, "spec"))
        self.assertIn(c["ref_paths"]["hero"], createmod.stage_brief(c, "spec"))
        (app.CREATE_DIR / c["id"] / "spec.md").write_text("# spec\n" + "Feather fan: exactly 13 feathers. " * 10)
        app.board_set(c["task_id"], "done", "spec written")
        for _ in range(3):
            await asyncio.sleep(0)
        self.assertEqual((c["stage"], c["helper"], c["status"]), ("model", "modeler", "making"))
        self.assertIn("spec.md", [o["name"] for o in c["outputs"]])
        app.board_set(c["task_id"], "done", "built")
        await asyncio.sleep(0)
        self.assertEqual(c["status"], "ready")
        self.assertFalse(any("/refs/" in o["url"] for o in c["outputs"]))

    async def test_spec_method_failures(self):
        c = createmod.new_creation("assets", "lamp")
        app.creations.append(c)
        await app.start_creation(c, createmod.stage_brief(c, "refs"), "Neo")
        app.board_set(c["task_id"], "done", "forgot to draw")    # no hero image -> not approvable
        self.assertEqual(c["status"], "failed")
        c["stage"] = "spec"
        await app.start_creation(c, "spec", "Neo")
        app.board_set(c["task_id"], "done", "no spec file")
        self.assertEqual(c["status"], "failed")

    async def test_svg_served_without_scripts(self):
        (app.CREATE_DIR / "C2" / "refs").mkdir(parents=True, exist_ok=True)
        (app.CREATE_DIR / "C2" / "refs" / "hero.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        r = TestClient(app.app).get("/files/create/C2/refs/hero.svg")
        self.assertEqual(r.headers["content-type"], "image/svg+xml")
        self.assertIn("default-src 'none'", r.headers["content-security-policy"])


class SpecGateWebSocketTests(unittest.TestCase):
    """the approval gate over the real WebSocket: approve only when the references are waiting"""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree(app.ROOT / "game-template", root / "workspace")
        self.saved = {k: getattr(app, k) for k in ("WORKSPACE", "VAULT", "BOARD_FILE", "STATE_FILE", "ASSET_FILE", "ASSET_LUAU", "UPLOADS",
                                                    "SCREENS", "PLAN_FILE", "AUDIT_FILE", "ENGINE_FILE", "QUICK_FILE", "PREVIEWS",
                                                    "CREATE_DIR", "CREATE_FILE", "EVENTS_FILE", "board", "plan", "assets", "engines")}
        self.addCleanup(self.restore)
        self.calls = []

        async def fake_run_agent(aid, text, **kw):
            self.calls.append((aid, text))
        for p in (patch.multiple(app, ROOT=root, GAMES_FILE=root / "games.json", run_agent=fake_run_agent),
                  patch.dict(app.CONFIG, {"verify_on_start": False, "update_check": False})):
            p.start()
            self.addCleanup(p.stop)
        app.apply_game_paths("main")
        app.reload_game_state()

    def restore(self):
        for k, v in self.saved.items():
            setattr(app, k, v)
        app.reload_game_state()

    def test_gate(self):
        import time as _t
        c = createmod.new_creation("assets", "turkey rail gun")
        c["status"] = "making"
        app.creations.append(c)
        with TestClient(app.app) as client, client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "hello", "name": "Neo", "color": "#3b82f6"})
            ws.send_json({"type": "create_refs_ok", "id": c["id"]})     # still drawing: refused
            _t.sleep(0.2)
            self.assertEqual(c["stage"], "refs")
            refs = app.CREATE_DIR / c["id"] / "refs"
            refs.mkdir(parents=True)
            (refs / "hero.svg").write_text("<svg/>")
            c["status"] = "approve"
            (app.UPLOADS / "mine.png").write_bytes(b"png")
            ws.send_json({"type": "create_ref_set", "id": c["id"], "view": "exploded",
                          "files": [{"kind": "image", "path": "vault/uploads/mine.png", "url": "/files/uploads/mine.png"}]})
            ws.send_json({"type": "create_refs_redo", "id": c["id"], "text": "make the stock bigger"})
            _t.sleep(0.3)
            self.assertTrue((refs / "exploded.png").is_file())
            self.assertEqual(c["ref_round"], 2)
            self.assertEqual(self.calls[-1][0], "artist")
            self.assertIn("make the stock bigger", self.calls[-1][1])
            app.board_set(c["task_id"], "done", "redrawn")
            _t.sleep(0.1)
            self.assertEqual(c["status"], "approve")
            ws.send_json({"type": "create_add", "id": c["id"]})        # can't add an unbuilt model
            ws.send_json({"type": "create_refs_ok", "id": c["id"]})
            _t.sleep(0.3)
            self.assertEqual((c["stage"], c["helper"]), ("spec", "artist"))
            self.assertIn("APPROVED", self.calls[-1][1])
            self.assertNotEqual(c["status"], "added")


class LiveopsTests(unittest.TestCase):
    def test_schedule_luau_is_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            evs = [{"id": "E1", "name": 'Turkey "Toss" Weekend', "kind": "double_coins", "start": 2000, "end": 3000, "what": ""},
                   {"id": "E0", "name": "Snow", "kind": "holiday", "start": 1000, "end": 1500, "what": ""}]
            with patch.object(app, "WORKSPACE", ws), patch.object(app, "events", evs):
                app.write_events_luau()
            text = (ws / "src/shared/config/LiveEvents.luau").read_text()
        self.assertLess(text.index('"E0"'), text.index('"E1"'))   # sorted by start
        self.assertIn('name = "Turkey \\"Toss\\" Weekend"', text)   # quotes escaped
        self.assertIn("multipliers = { Coins = 2 }", text)
        self.assertIn("startsAt = 2000, endsAt = 3000", text)

    def test_event_brief_mentions_schedule_and_server_authority(self):
        e = {"id": "E1", "name": "2x Coins", "kind": "double_coins", "start": time.time(), "end": time.time() + 3600, "what": ""}
        t = app.event_text(e)
        self.assertIn("LiveEvents.luau", t)
        self.assertIn("server decides", t)


if __name__ == "__main__":
    unittest.main()
