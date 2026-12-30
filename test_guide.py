"""The first game guide: every step is checked for real, and code syncs from the game that is open."""
import asyncio
import json
import os
import stat
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import guide
import setupcheck
import teamweb

# a pretend Studio: world.json says which places are open and which game folder Rojo is connected to
FAKE = textwrap.dedent('''
    import json, sys
    from pathlib import Path
    W = Path(sys.argv[1])
    for line in sys.stdin:
        m = json.loads(line); i = m.get("id"); w = json.loads(W.read_text())
        if m.get("method") == "initialize":
            r = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake"}}
        elif m.get("method") == "tools/list":
            r = {"tools": [{"name": n, "inputSchema": {"type": "object"}} for n in ("list_roblox_studios", "execute_luau")]}
        elif m.get("method") == "tools/call":
            n = m["params"]["name"]; code = m["params"]["arguments"].get("code", "")
            if n == "list_roblox_studios":
                t = json.dumps({"studios": [{"id": f"s{k}", "name": "x"} for k in range(w["open"])]})
            elif "VillageSetupCheck" in code:
                f = Path(w["folder"]) / "src/shared/VillageSetupCheck.txt" if w["folder"] else None
                t = json.dumps({"place": w["place"], "name": "Tiny Garden", "shared": bool(f), "mark": f.read_text() if f and f.is_file() else ""})
            elif "Instance.new" in code:
                w["block"] = True; W.write_text(json.dumps(w)); t = "block ready"
            else:
                w["block"] = False; W.write_text(json.dumps(w)); t = "block gone"
            r = {"content": [{"type": "text", "text": t}]}
        else:
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": i, "result": r}), flush=True)
''')


class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.tmp = Path(t.name)
        (self.tmp / "fake.py").write_text(FAKE); self.world = self.tmp / "world.json"
        self.ws = self.tmp / "game"; self.ws.mkdir()
        (self.ws / "default.project.json").write_text('{"name": "tiny-garden"}')
        self.srv = {"command": sys.executable, "args": [str(self.tmp / "fake.py"), str(self.world)]}
        self.set()

    def set(self, **k):
        self.world.write_text(json.dumps({"open": 1, "place": 77, "folder": "", "block": False, **k}))


class StudioSteps(Base):
    async def test_place_says_what_is_missing(self):
        for world, ok, word in (({"open": 0}, False, "No place"), ({"open": 2}, False, "Close the others"), ({"place": 0}, False, "Save to Roblox"), ({}, True, "open and saved")):
            self.set(**world)
            s = guide.place_step(await guide.look(self.srv))
            self.assertEqual(s["ok"], ok); self.assertIn(word, s["msg"])
        s = guide.place_step(await guide.look({"command": "no-such-program", "args": []}))
        self.assertFalse(s["ok"]); self.assertIn("isn't answering", s["msg"])

    async def test_sync_is_only_ok_when_this_games_file_arrives_in_studio(self):
        mark = guide.put_mark(self.ws)
        self.assertEqual(mark, guide.put_mark(self.ws))
        seen = await guide.look(self.srv)
        for rojo, word in (("off", "isn't running"), ("other", "another game"), ("ok", "press Connect")):
            s = guide.sync_step(rojo, seen, mark); self.assertFalse(s["ok"]); self.assertIn(word, s["msg"])
        old = self.tmp / "oldgame"; (old / "src/shared").mkdir(parents=True)      # Studio still has a different game
        self.set(folder=str(old))
        self.assertFalse(guide.sync_step("ok", await guide.look(self.srv), mark)["ok"])
        self.set(folder=str(self.ws))
        self.assertTrue(guide.sync_step("ok", await guide.look(self.srv), mark)["ok"])
        guide.drop_mark(self.ws); guide.drop_mark(self.ws)
        self.assertFalse(guide.mark_file(self.ws).exists())

    async def test_block_goes_in_and_out(self):
        self.assertTrue(await guide.block(self.srv, True)); self.assertTrue(json.loads(self.world.read_text())["block"])
        self.assertTrue(await guide.block(self.srv, False)); self.assertFalse(json.loads(self.world.read_text())["block"])


class RojoFollowsTheGame(Base):
    def test_state(self):
        for now, want in ((None, "off"), ("tiny-garden", "ok"), ("agent-village-game", "other"), ("yes", "ok")):
            with patch.object(setupcheck, "rojo_serving", return_value=now):
                self.assertEqual(setupcheck.rojo_state(self.ws), want)

    def test_other_game_is_stopped_first_and_ours_is_left_alone(self):
        now = {"v": "agent-village-game"}
        with patch.object(setupcheck, "rojo_serving", side_effect=lambda: now["v"]), \
             patch.object(setupcheck, "stop_rojo", side_effect=lambda: now.update(v=None)) as stop, \
             patch.object(setupcheck.subprocess, "Popen", side_effect=lambda *a, **k: now.update(v="tiny-garden")) as start:
            self.assertTrue(setupcheck.start_rojo(self.ws))
            self.assertEqual(start.call_args.kwargs["cwd"], str(self.ws))
            self.assertTrue(setupcheck.start_rojo(self.ws))
        self.assertEqual((stop.call_count, start.call_count), (1, 1))

    def test_only_a_program_called_rojo_is_ever_stopped(self):
        class R:
            def __init__(s, out): s.stdout = out
        for win, who, killed in ((True, '"rojo.exe","50"', True), (True, '"node.exe","50"', False), (False, "rojo\n", True), (False, "node\n", False)):
            calls = []

            def run(cmd, **k):
                calls.append(cmd[0])
                return R({"netstat": "  TCP    127.0.0.1:34872   0.0.0.0:0   LISTENING   50\n  TCP  1.1.1.1:34872  2.2.2.2:1  ESTABLISHED  60\n",
                          "lsof": "50\n", "tasklist": who, "ps": who}.get(cmd[0], ""))
            with patch.object(setupcheck, "WIN", win), patch.object(setupcheck.subprocess, "run", run), patch.object(setupcheck.os, "kill") as kill:
                setupcheck.stop_rojo()
            self.assertEqual("taskkill" in calls or kill.called, killed, (win, who))

    async def test_helpers_wait_when_studio_gets_another_games_code(self):
        with patch.object(app.uploader, "studio_ready", AsyncMock(return_value=(True, ""))), patch.object(app, "studio_server", return_value=self.srv), \
             patch.object(setupcheck, "rojo_state", return_value="other"), patch.object(app, "emit", AsyncMock()):
            got = await app.studio_check()
        self.assertIn("another game", json.dumps(got) + json.dumps(app.studio_gate, default=str))


class PcSteps(Base):
    def test_the_examples_placeholder_is_not_a_connection(self):
        self.assertFalse(setupcheck.studio_linked({"mcp_servers": {"Roblox_Studio": {"command": "PASTE THE COMMAND"}}}))
        self.assertFalse(setupcheck.studio_linked({}))
        self.assertTrue(setupcheck.studio_linked({"mcp_servers": {"Roblox_Studio": setupcheck.studio_entry()}}))

    async def test_link_button_never_writes_into_the_example(self):
        (self.tmp / "config.example.json").write_text('{"model": "x", "mcp_servers": {"Roblox_Studio": {"command": "PASTE"}}}')
        cfg = {}
        with patch.object(setupcheck, "ROOT", self.tmp):
            ok, _ = await setupcheck.run_fix("studio_mcp", cfg, self.ws)
        self.assertTrue(ok)
        self.assertIn("PASTE", (self.tmp / "config.example.json").read_text())
        self.assertNotIn("PASTE", (self.tmp / "config.json").read_text())
        self.assertTrue(setupcheck.studio_linked(cfg))

    def test_a_new_program_is_found_without_a_restart(self):
        b = self.tmp / ".local" / "bin"; b.mkdir(parents=True)
        f = b / "claude-xyz"; f.write_text("#!/bin/sh\n"); f.chmod(f.stat().st_mode | stat.S_IEXEC)
        with patch.object(setupcheck.Path, "home", return_value=self.tmp), patch.dict(os.environ):
            self.assertIsNone(app.shutil.which("claude-xyz"))
            setupcheck.refresh_path(); setupcheck.refresh_path()
            self.assertTrue(app.shutil.which("claude-xyz"))
            self.assertEqual(os.environ["PATH"].split(os.pathsep).count(str(b)), 1)

    def test_mac_sign_in(self):
        with patch.object(setupcheck.Path, "home", return_value=self.tmp), patch.dict(os.environ), patch.object(setupcheck.sys, "platform", "darwin"):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            self.assertFalse(setupcheck.claude_signed_in())
            (self.tmp / ".claude.json").write_text('{"oauthAccount": {"x": 1}}')
            self.assertTrue(setupcheck.claude_signed_in())


class GuideFlow(Base):
    def setUp(self):
        super().setUp()
        for p in (patch.object(app, "PREFS_FILE", self.tmp / "prefs.json"), patch.dict(app.prefs, clear=False), patch.object(app, "WORKSPACE", self.ws),
                  patch.object(app, "studio_server", return_value=self.srv), patch.object(app, "active_game", return_value="tiny-garden"), patch.object(app, "plan", None),
                  patch.object(app, "games_summary", return_value=[{"slug": "main", "name": "First", "active": False}, {"slug": "tiny-garden", "name": "Tiny Garden", "active": True}])):
            p.start(); self.addCleanup(p.stop)
        app.prefs.pop("guide", None)

    async def test_progress_is_saved_and_a_wrong_step_name_is_ignored(self):
        await app.guide_do({"do": "save", "step": "place", "open": True}, "N")
        await app.guide_do({"do": "save", "step": "<x>"}, "N")
        self.assertEqual(json.loads((self.tmp / "prefs.json").read_text())["guide"], {"step": "place", "open": True})

    async def test_studio_is_only_asked_when_needed(self):
        with patch.object(guide, "look", AsyncMock(return_value={"open": 0})) as look, patch.object(setupcheck, "studio_linked", return_value=True):
            for s in ("", "claude", "tools", "link", "game", "plan"):
                await app.guide_state(s)
            look.assert_not_called()
            await app.guide_state("place"); self.assertEqual(look.call_count, 1)

    async def test_sync_step_from_start_to_done_leaves_no_test_file(self):
        app.guide_save(game="tiny-garden")
        with patch.object(setupcheck, "studio_linked", return_value=True), patch.object(setupcheck, "rojo_state", return_value="ok"):
            self.assertFalse((await app.guide_state("sync"))["steps"]["sync"]["ok"])
            self.set(folder=str(self.ws))
            self.assertTrue((await app.guide_state("sync"))["steps"]["sync"]["ok"])
            self.assertFalse(guide.mark_file(self.ws).exists())
            self.assertTrue((await app.guide_state("test"))["steps"]["sync"]["ok"])      # stays done

    async def test_seeing_the_block_removes_it(self):
        app.guide_save(game="tiny-garden")
        self.assertTrue((await app.guide_do({"do": "block_on"}, "N"))[0])
        self.assertTrue((await app.guide_do({"do": "saw_block"}, "N"))[0])
        self.assertFalse(json.loads(self.world.read_text())["block"])
        self.assertTrue((await app.guide_state("plan"))["steps"]["test"]["ok"])

    async def test_making_a_game_costs_nothing_and_the_planner_starts_once(self):
        with patch.object(app, "create_game", return_value="tiny-garden"), patch.object(app, "switch_game", AsyncMock(return_value=None)), \
             patch.object(app, "game_busy", return_value=""), patch.object(app, "run_agent", AsyncMock()) as run, patch.object(app, "log"), patch.dict(app.mission):
            self.assertTrue((await app.guide_do({"do": "game", "name": "Tiny Garden", "idea": "Grow plants and sell them."}, "N"))[0])
            await asyncio.sleep(0); run.assert_not_called()
            self.assertFalse((await app.guide_do({"do": "plan", "idea": "hi"}, "N"))[0])
            for _ in range(2):
                self.assertTrue((await app.guide_do({"do": "plan"}, "N"))[0])
            await asyncio.sleep(0)
            self.assertEqual(run.call_count, 1); self.assertIn("Grow plants", run.call_args[0][1])
        self.assertTrue((await app.guide_state("plan"))["steps"]["plan"]["ok"])

    async def test_waiting_steps_never_read_as_done(self):
        app.guide_save(game="tiny-garden")
        for s, m in (await app.guide_state(""))["steps"].items():
            if not m["ok"]:
                self.assertNotRegex(m["msg"], "You saw|has your idea|^Connected|is open and saved")

    async def test_a_checked_place_stays_done_on_later_steps(self):
        app.guide_save(game="tiny-garden")
        with patch.object(setupcheck, "studio_linked", return_value=True), patch.object(app, "run_verify", AsyncMock()):
            self.assertTrue((await app.guide_state("place"))["steps"]["place"]["ok"])
            self.assertTrue((await app.guide_state("plan"))["steps"]["place"]["ok"])
            self.set(open=0)
            self.assertFalse((await app.guide_state("place"))["steps"]["place"]["ok"])      # looked again: closed now

    async def test_a_busy_or_unknown_game_is_refused(self):
        with patch.object(app, "game_busy", return_value="Helpers are still working in this game."), patch.object(app, "switch_game", AsyncMock()) as sw:
            self.assertFalse((await app.guide_do({"do": "game", "name": "A"}, "N"))[0]); sw.assert_not_called()
        with patch.object(app, "game_busy", return_value=""):
            self.assertFalse((await app.guide_do({"do": "game_use", "slug": "../x"}, "N"))[0])
        self.assertFalse((await app.guide_do({"do": "rm -rf"}, "N"))[0])

    def test_guests_and_viewers_cannot_use_it(self):
        self.assertIn("guide_do", app.EDITOR_ONLY)
        for k in ("guide_do", "guide_get"):
            self.assertNotIn(k, teamweb.GUEST_WS)
        for k in ("guide", "guide_msg"):
            self.assertNotIn(k, teamweb.GUEST_EVENTS)

    def test_every_step_is_on_the_screen_too(self):
        js = (Path(app.__file__).parent / "static" / "guide.js").read_text(encoding="utf-8")
        at = [js.index("{ id: '%s'" % s) for s in guide.STEPS]
        self.assertEqual(at, sorted(at))


if __name__ == "__main__":
    unittest.main()
