"""Figma connection: who gets it, read-only enforcement, per-game file link, setup + test. No real Figma here."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

import app
import setupcheck


class FigmaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.games = Path(self.tmp.name) / "games.json"
        self.games.write_text(json.dumps({"active": "main", "games": [{"slug": "main", "name": "Obby"}]}))
        for p in (patch.object(app, "GAMES_FILE", self.games), patch.object(app, "active_game", lambda: "main"),
                  patch.dict(app.CONFIG, {"figma_enabled": True, "mcp_servers": {"Roblox_Studio": {"command": "x", "args": []}}})):
            p.start()
            self.addCleanup(p.stop)

    def test_who_gets_figma(self):
        self.assertEqual(app.servers_for("ui")["figma"]["url"], "https://mcp.figma.com/mcp")
        self.assertIn("figma", app.servers_for("critic"))
        self.assertNotIn("figma", app.servers_for("scripter"))
        self.assertEqual(app.servers_for("librarian"), {})
        with patch.dict(app.CONFIG, {"figma_enabled": False}):
            self.assertNotIn("figma", app.servers_for("ui"))
        # the local-program checks still only see Studio
        self.assertNotIn("figma", app.CONFIG["mcp_servers"])

    async def test_look_only_helpers_cannot_change_designs(self):
        critic, ui = app.make_permission("critic"), app.make_permission("ui")
        self.assertIsInstance(await critic("mcp__figma__use_figma", {}, None), PermissionResultDeny)
        self.assertIsInstance(await critic("mcp__figma__get_screenshot", {"nodeId": "1:2"}, None), PermissionResultAllow)
        self.assertIsInstance(await ui("mcp__figma__use_figma", {}, None), PermissionResultAllow)

    @patch.object(app, "codex_bin", lambda: "codex")
    def test_codex_gets_url_only_for_designers(self):
        self.assertIn('mcp_servers.figma.url="https://mcp.figma.com/mcp"', " ".join(app.codex_args("ui", "hi", [])))
        self.assertNotIn("figma", " ".join(app.codex_args("critic", "hi", [])))

    def test_per_game_file_and_note(self):
        self.assertIn("create one (create_new_file)", app.figma_note("ui"))
        self.assertIn("look at it", app.figma_note("critic"))
        self.assertEqual(app.figma_note("scripter"), "")
        self.assertIn("isn't a Figma file link", app.set_figma_file("https://evil.example/x"))
        self.assertEqual(app.set_figma_file("https://www.figma.com/design/AbC123/Obby-UI"), "")
        self.assertEqual(app.figma_file(), "https://www.figma.com/design/AbC123/Obby-UI")
        self.assertIn("figma.com/design/AbC123", app.figma_note("ui"))

    async def test_connection_test_parses_answer(self):
        saved = []
        with patch.object(setupcheck, "_save_config", lambda c, keys=(): saved.append(keys)):
            with patch.object(app, "run_agent", AsyncMock(return_value="FIGMA_OK neo@example.com")):
                ok, msg = await app.figma_test()
            self.assertTrue(ok)
            self.assertEqual(app.CONFIG["figma_user"], "neo@example.com")
            with patch.object(app, "run_agent", AsyncMock(return_value="FIGMA_MISSING")):
                ok, msg = await app.figma_test()
            self.assertFalse(ok)
            self.assertTrue(app.CONFIG["figma_failed"])
        self.assertNotIn("ui", app.quick_jobs)

    async def test_setup_row_and_connect_fix(self):
        cfg = {"figma_enabled": False}
        rows = {r["id"]: r for r in setupcheck.check_all(cfg, Path(self.tmp.name))}
        self.assertEqual(rows["figma"]["fix"]["label"], "Connect Figma")
        self.assertEqual(rows["figma"]["status"], "warn")          # optional
        calls, consoles = [], []

        async def fake_run(args, cwd, timeout=300):
            calls.append(args)
            return 0, "Added HTTP MCP server figma"
        with patch.object(setupcheck, "run_cmd", fake_run), patch.object(setupcheck, "new_console", lambda c, cwd: consoles.append(c)), \
                patch.object(setupcheck, "_save_config", lambda c, keys=(): None), \
                patch.object(setupcheck.shutil, "which", lambda n: "/bin/" + n if n in ("claude",) else None):
            ok, msg = await setupcheck.run_fix("figma", cfg, Path(self.tmp.name))
        self.assertTrue(ok)
        self.assertTrue(cfg["figma_enabled"])
        self.assertIn("https://mcp.figma.com/mcp", " ".join(calls[0]))
        self.assertIn("--transport", calls[0])
        self.assertEqual(consoles, ["claude"])
        self.assertIn("/mcp", msg)
        rows = {r["id"]: r for r in setupcheck.check_all(cfg, Path(self.tmp.name))}
        self.assertEqual(rows["figma"]["fix"]["label"], "Test Figma")


if __name__ == "__main__":
    unittest.main()
