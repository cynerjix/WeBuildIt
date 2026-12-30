import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

import uploader

FAKE = str(Path(__file__).parent / "tests_fake" / "fake_studio.py")


def srv(mode="ok"):
    return {"command": sys.executable, "args": [FAKE, mode]}


class UploaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fbx = Path(self.tmp.name) / "Dog_rigged.fbx"
        self.fbx.write_bytes(b"fbx")

    def tearDown(self):
        self.tmp.cleanup()

    def test_upload_model_gets_id(self):
        aid = asyncio.run(uploader.upload(srv(), self.fbx, "model", "Dog", poll_every=0.05))
        self.assertEqual(aid, "987654321")

    def test_missing_permission_is_explained(self):
        with self.assertRaises(uploader.UploadError) as e:
            asyncio.run(uploader.upload(srv("noscope"), self.fbx, "model", "Dog", poll_every=0.05))
        self.assertIn("MCP Permissions", str(e.exception))

    def test_fbx_animation_refused_nicely(self):
        with self.assertRaises(uploader.UploadError) as e:
            uploader.pick_type("animation", self.fbx)
        self.assertIn("Animation Editor", str(e.exception))

    def test_animation_packaged_as_binary(self):
        import json, os, shutil as sh
        if not sh.which("rojo") and os.path.exists("/tmp/rojobin/rojo"):
            os.environ["PATH"] += os.pathsep + "/tmp/rojobin"
        if not sh.which("rojo"):
            self.skipTest("rojo not installed")
        import anim_rbxmx
        from test_anim_rbxmx import r15_data
        fbx = Path(self.tmp.name) / "Hit.fbx"
        fbx.write_bytes(b"x")
        (Path(self.tmp.name) / "Hit.anim.json").write_text(json.dumps(r15_data(-22)))
        out = asyncio.run(uploader.to_binary(anim_rbxmx.convert_file(fbx)))
        self.assertEqual(out.suffix, ".rbxm")
        self.assertTrue(out.read_bytes().startswith(b"<roblox!"))
        self.assertEqual(uploader.pick_type("animation", out), "Animation")

    def test_studio_ready_states(self):
        self.assertEqual(asyncio.run(uploader.studio_ready(srv())), (True, ""))
        ok, why = asyncio.run(uploader.studio_ready(srv("noplace")))
        self.assertFalse(ok)
        self.assertIn("Open your game's place", why)
        ok, why = asyncio.run(uploader.studio_ready(srv("nocode")))
        self.assertFalse(ok)
        self.assertIn("Rojo > Connect", why)

    def test_types(self):
        self.assertEqual(uploader.pick_type("texture", Path("a.png")), "Decal")
        self.assertEqual(uploader.pick_type("sound", Path("a.ogg")), "Audio")
        self.assertEqual(uploader.pick_type("animation", Path("a.rbxm")), "Animation")
        self.assertEqual(uploader.pick_type("whatever", Path("a.glb")), "Model")
        with self.assertRaises(uploader.UploadError):
            uploader.pick_type("model", Path("a.blend"))


if __name__ == "__main__":
    unittest.main()
