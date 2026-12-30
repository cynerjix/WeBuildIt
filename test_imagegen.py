"""ChatGPT image generation (imagegen.py) + how the village uses it."""
import asyncio
import base64
import io
import json
import subprocess
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image

import app
import create
import imagegen


def png_bytes(color=(255, 200, 0, 255), size=(8, 8)):
    b = io.BytesIO()
    Image.new("RGBA", size, color).save(b, "PNG")
    return b.getvalue()


def jpg_bytes():
    b = io.BytesIO()
    Image.new("RGB", (8, 8), (0, 0, 255)).save(b, "JPEG")
    return b.getvalue()


class CodexEngineTests(unittest.TestCase):
    def test_prompt_is_one_image_copied_here(self):
        p = imagegen.build_prompt("a gold coin icon", "square", True, 2)
        self.assertTrue(p.startswith("$imagegen a gold coin icon"))
        for bit in ("1024x1024", "Transparent", "2 attached", "ONE image", "result.png"):
            self.assertIn(bit, p)

    def test_result_png_in_scratch_folder_is_used_and_cleaned_up(self):
        seen = {}

        def run(args, cwd=None, **kw):
            seen["args"], seen["cwd"] = args, cwd
            Path(cwd, "result.png").write_bytes(png_bytes())
            return subprocess.CompletedProcess(args, 0, '{"type":"turn.completed"}\n', "")
        with tempfile.TemporaryDirectory() as d:
            ref = Path(d, "ref.png")
            ref.write_bytes(png_bytes())
            out = Path(d, "vault/art/Coin.png")
            res = imagegen.via_codex("codex", "coin", out, [ref], "square", True, run=run, home=Path(d, "home"))
            self.assertTrue(res["ok"], res)
            self.assertEqual(imagegen.sniff_image(out), "png")
            a = seen["args"]
            self.assertEqual(a[:2], ["codex", "exec"])
            self.assertIn('sandbox_mode="workspace-write"', a)
            self.assertEqual(a[a.index("-C") + 1], seen["cwd"])
            self.assertEqual(a[a.index("-i") + 1], str(ref))
            self.assertFalse(Path(seen["cwd"]).exists())          # scratch folder removed

    def test_falls_back_to_codex_generated_images_and_converts_jpg(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d, "home")

            def run(args, cwd=None, **kw):
                (home / "generated_images" / "s1").mkdir(parents=True)
                (home / "generated_images" / "s1" / "ig_1.jpg").write_bytes(jpg_bytes())
                return subprocess.CompletedProcess(args, 0, "", "")
            out = Path(d, "x.png")
            self.assertTrue(imagegen.via_codex("codex", "x", out, run=run, home=home)["ok"])
            self.assertEqual(imagegen.sniff_image(out), "png")          # re-saved as a real PNG

    def test_old_images_and_failures(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d, "home")
            old = home / "generated_images" / "old.png"
            old.parent.mkdir(parents=True)
            old.write_bytes(png_bytes())
            import os
            os.utime(old, (1, 1))                                    # made long before this request: never picked

            def run(args, cwd=None, **kw):
                return subprocess.CompletedProcess(args, 1, json.dumps({"type": "error", "message": "You've hit your usage limit"}), "")
            res = imagegen.via_codex("codex", "x", Path(d, "x.png"), run=run, home=home)
            self.assertFalse(res["ok"])
            self.assertIn("usage limit", res["error"])

    def test_status(self):
        def r(code, out):
            return lambda *a, **k: subprocess.CompletedProcess(a, code, out, "")
        self.assertFalse(imagegen.codex_status(None)[0])
        self.assertTrue(imagegen.codex_status("codex", run=r(0, "Logged in using ChatGPT"))[0])
        self.assertFalse(imagegen.codex_status("codex", run=r(1, "Not logged in"))[0])
        self.assertIn("API key", imagegen.codex_status("codex", run=r(0, "Logged in using an API key - sk-***"))[1])


class ApiEngineTests(unittest.TestCase):
    def test_generate_and_edit(self):
        calls = []

        def post(url, key, body, ctype, timeout):
            calls.append((url, key, body, ctype))
            return {"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "a.png")
            self.assertTrue(imagegen.via_api("sk-test", "coin", out, post=post)["ok"])
            self.assertTrue(calls[0][0].endswith("/generations"))
            self.assertEqual(json.loads(calls[0][2])["model"], "gpt-image-2")
            ref = Path(d, "r.png")
            ref.write_bytes(png_bytes())
            self.assertTrue(imagegen.via_api("sk-test", "coin", out, [ref], transparent=True, post=post)["ok"])
            self.assertTrue(calls[1][0].endswith("/edits"))
            self.assertIn(b'name="image[]"', calls[1][2])
            self.assertIn(b"transparent", calls[1][2])

    def test_retries_without_transparency_and_reports_errors(self):
        n = []

        def post(url, key, body, ctype, timeout):
            n.append(json.loads(body))
            if "background" in n[-1]:
                raise urllib.error.HTTPError(url, 400, "bad", {}, io.BytesIO(b'{"error":{"message":"background not supported"}}'))
            return {"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]}
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(imagegen.via_api("k", "x", Path(d, "a.png"), transparent=True, post=post)["ok"])
            self.assertEqual(len(n), 2)

            def bad(url, key, body, ctype, timeout):
                raise urllib.error.HTTPError(url, 401, "no", {}, io.BytesIO(b'{"error":{"message":"Incorrect API key"}}'))
            res = imagegen.via_api("k", "x", Path(d, "b.png"), post=bad)
            self.assertIn("401", res["error"])
            self.assertNotIn("k", res["error"].replace("key", ""))   # key itself never echoed

    def test_engine_choice(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "a.png")
            self.assertIn("off", imagegen.generate({"image_engine": "off"}, "codex", "x", out)["error"])
            self.assertIn("openai_api_key", imagegen.generate({"image_engine": "api"}, "codex", "x", out)["error"])
            self.assertIn("Codex isn't installed", imagegen.generate({}, None, "x", out)["error"])


class VillageImageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        (self.ws / "screens").mkdir()
        for p in (patch.object(app, "WORKSPACE", self.ws), patch.object(app, "SCREENS", self.ws / "screens"),
                  patch.object(app, "emit", AsyncMock()), patch.object(app, "note_output", AsyncMock()),
                  patch.object(app, "log", lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)

    def fake_generate(self, config, codex, prompt, out, refs, size, transparent):
        self.got = {"prompt": prompt, "refs": refs, "size": size, "transparent": transparent}
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png_bytes())
        return {"ok": True, "engine": "chatgpt", "path": out}

    def test_make_image_saves_shows_and_stays_in_lane(self):
        (self.ws / "vault" / "create").mkdir(parents=True)
        (self.ws / "vault" / "create" / "u.png").write_bytes(png_bytes())
        with patch.object(app.imagegen, "generate", self.fake_generate):
            ok, text = asyncio.run(app.make_image("ui", "shop mockup", "vault/design/mockups/shop", ["vault/create/u.png", "../../etc/x.png"], "wide"))
            self.assertTrue(ok, text)
            self.assertTrue((self.ws / "vault/design/mockups/shop.png").is_file())
            self.assertEqual(len(list((self.ws / "screens").glob("ui-gen-*.png"))), 1)      # shown in chat
            self.assertEqual([p.name for p in self.got["refs"]], ["u.png"])
            ok, text = asyncio.run(app.make_image("ui", "x", "src/server/evil.png"))
            self.assertFalse(ok)
            self.assertIn("outside your lane", text)
            ok, text = asyncio.run(app.make_image("artist", "x", "../outside.png"))
            self.assertFalse(ok)

    def test_failure_is_explained(self):
        with patch.object(app.imagegen, "generate", lambda *a: {"ok": False, "error": "ChatGPT usage limit reached"}):
            ok, text = asyncio.run(app.make_image("artist", "x", "vault/art/a.png"))
        self.assertFalse(ok)
        self.assertIn("usage limit", text)

    def test_who_gets_the_tool(self):
        self.assertTrue({"artist", "ui", "vfx", "cinematic", "modeler"} <= app.IMAGE_AGENTS)
        self.assertNotIn("scripter", app.IMAGE_AGENTS)
        with patch.dict(app.CONFIG, {"image_engine": "off"}):
            self.assertFalse(app.images_on())
        with patch.dict(app.CONFIG, {"image_engine": "chatgpt"}):
            self.assertTrue(app.images_on())


class CreateBriefTests(unittest.TestCase):
    def test_spec_refs_use_chatgpt_when_on(self):
        c = create.new_creation("assets", "a phoenix sword")
        on = create.stage_brief(c, "refs", images=True)
        self.assertIn("generate_image", on)
        self.assertIn("refs/hero.png", on)
        self.assertIn("legend.md", on)
        off = create.stage_brief(c, "refs")
        self.assertIn("refs/hero.svg", off)
        self.assertNotIn("generate_image", off)

    def test_thumbnails_use_chatgpt_when_on(self):
        c = create.new_creation("thumbnails", "pet egg hatch", opts={"words": "NEW PETS"})
        on = create.brief(c, Path("x"), images=True)
        self.assertIn("thumb-1.png", on)
        self.assertIn("NEW PETS", on)
        self.assertNotIn("thumb-1.png", create.brief(c, Path("x")))


if __name__ == "__main__":
    unittest.main()
