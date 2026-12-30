"""SFXMint sound library: which helpers get it, the key stays private, and save_sound only takes audio from sfxmint."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app


class SoundLibraryTests(unittest.TestCase):
    def test_sound_helpers_get_the_server_others_dont(self):
        with patch.dict(app.CONFIG, {"sfx_enabled": True}, clear=False):
            self.assertIn("sfxmint", app.servers_for("sound"))
            self.assertIn("sfxmint", app.servers_for("ui"))
            self.assertNotIn("sfxmint", app.servers_for("scripter"))
            self.assertNotIn("sfxmint", app.servers_for("librarian"))
            self.assertIn("save_sound", app.sfx_note("sound"))
            self.assertEqual(app.sfx_note("scripter"), "")
        with patch.dict(app.CONFIG, {"sfx_enabled": False}):
            self.assertNotIn("sfxmint", app.servers_for("sound"))

    def test_key_only_goes_in_the_sfxmint_header(self):
        with patch.dict(app.CONFIG, {"sfxmint_key": "sfx_live_secret"}):
            srv = app.sfx_server()
            self.assertEqual(srv["headers"]["Authorization"], "Bearer sfx_live_secret")
            self.assertNotIn("secret", app.sfx_note("sound"))
        with patch.dict(app.CONFIG, {"sfxmint_key": ""}):
            self.assertNotIn("headers", app.sfx_server())

    def test_download_rules(self):
        with tempfile.TemporaryDirectory() as d, patch.object(app, "WORKSPACE", Path(d)):
            ok = lambda url: ("audio/mpeg", b"ID3" + b"x" * 100)
            r = app.download_sound("https://cdn.sfxmint.com/s/click.mp3", "Shop Click!", fetch=ok)
            self.assertEqual((r["name"], r["file"]), ("ShopClick", "audio/ShopClick.mp3"))
            self.assertTrue((Path(d) / "audio" / "ShopClick.mp3").is_file())
            self.assertIn("error", app.download_sound("https://evil.example/click.mp3", "X", fetch=ok))
            self.assertIn("error", app.download_sound("http://sfxmint.com/click.mp3", "X", fetch=ok))
            self.assertIn("error", app.download_sound("https://sfxmint.com.evil.io/a.mp3", "X", fetch=ok))
            self.assertIn("error", app.download_sound("https://sfxmint.com/a.mp3", "X", fetch=lambda u: ("text/html", b"<html>")))
            big = lambda u: ("audio/wav", b"0" * (app.SFX_MAX_BYTES + 1))
            self.assertIn("error", app.download_sound("https://sfxmint.com/a.wav", "Big", fetch=big))
            self.assertIn("error", app.download_sound("https://sfxmint.com/a.mp3", "!!!", fetch=ok))

    def test_library_tools_are_allowed_without_build_checks(self):
        import asyncio
        perm = app.make_permission("sound")
        res = asyncio.run(perm("mcp__sfxmint__search_sounds", {"q": "coin"}, None))
        self.assertEqual(type(res).__name__, "PermissionResultAllow")


if __name__ == "__main__":
    unittest.main()


class SaveSoundToolTests(unittest.TestCase):
    def test_save_sound_queues_the_upload(self):
        """regression: save_sound used to call the request_asset tool object itself (not callable) and crashed"""
        import asyncio
        tools = {}
        real = app.create_sdk_mcp_server
        with tempfile.TemporaryDirectory() as d, patch.object(app, "WORKSPACE", Path(d)), \
                patch.dict(app.CONFIG, {"sfx_enabled": True}), patch.object(app, "assets", []), \
                patch.object(app, "push_assets", AsyncMock()), patch.object(app, "emit", AsyncMock()), \
                patch.object(app, "download_sound", lambda url, name: {"name": "Coin", "file": "audio/Coin.mp3", "kb": 3, "url": url}), \
                patch.object(app, "create_sdk_mcp_server", lambda n, tools=(): tools_box.update({t.name: t for t in tools}) or real(n, tools=tools)):
            tools_box = tools
            app.make_team_server("sound")
            (Path(d) / "audio").mkdir()
            (Path(d) / "audio" / "Coin.mp3").write_bytes(b"ID3")
            out = asyncio.run(tools["save_sound"].handler({"url": "https://sfxmint.com/c.mp3", "name": "Coin"}))
            self.assertIn("asked for it to be uploaded", out["content"][0]["text"])
            self.assertEqual(app.assets[-1]["name"], "Coin")
            self.assertIn("find_references", tools)          # sound helper also gets the reference library
