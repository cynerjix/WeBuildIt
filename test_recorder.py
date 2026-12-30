"""Recorder with fake Studio frames (the real capture needs Windows + Studio; that part is not testable here)."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image

import app
import recorder


def fake_frames(colors):
    it = iter(colors)

    def grab():
        c = next(it, None)
        return (Image.new("RGB", (1280, 720), c), "") if c else (None, "Roblox Studio isn't open")
    return grab


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_dedupes_resizes_and_builds_outputs(self):
        r = recorder.Recording(Path(self.tmp.name), "J1", "playtester", "test the shop",
                               grab=fake_frames([(10, 10, 10), (10, 10, 10), (200, 0, 0), (0, 200, 0)]))
        for _ in range(4):
            r.snap()
        s = r.stop()
        self.assertEqual(s["frames"], 3)                       # the repeated frame was skipped
        folder = Path(self.tmp.name) / "J1"
        self.assertTrue((folder / "recording.webp").exists() and (folder / "contact.jpg").exists())
        self.assertEqual(Image.open(r.frames[0]).width, recorder.WIDTH)
        self.assertGreater(Image.open(folder / "recording.webp").n_frames, 1)

    def test_caps_frames_keeping_start_and_end(self):
        n = 85

        def grab(i=iter(range(n))):
            k = next(i)
            img = Image.new("RGB", (1280, 720), (0, 0, 0))
            img.paste((255, 255, 255), ((k % 16) * 80, (k // 16) * 80, (k % 16) * 80 + 80, (k // 16) * 80 + 80))
            return img, ""
        r = recorder.Recording(Path(self.tmp.name), "J2", "critic", "", grab=grab)
        for _ in range(n):
            r.snap()
        self.assertEqual(len(r.frames), recorder.MAX_FRAMES)
        self.assertIn("frame-000", r.frames[0].name)

    def test_nothing_captured_reports_why(self):
        r = recorder.Recording(Path(self.tmp.name), "J3", "playtester", "", grab=fake_frames([]))
        r.snap()
        self.assertEqual(r.stop(), {"job": "J3", "agent": "playtester", "frames": 0, "problem": "Roblox Studio isn't open"})

    @unittest.skipIf(__import__("sys").platform == "win32", "on Windows this would look for a real Studio window")
    def test_off_windows_default_grab_says_so(self):
        img, why = recorder.default_grab()
        self.assertIsNone(img)
        self.assertIn("Windows", why)


class AppRecordingTests(unittest.IsolatedAsyncioTestCase):
    async def test_tester_job_records_and_lists(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        made = {}

        class FakeRec(recorder.Recording):
            def __init__(self, folder, job, agent, task, every=3):
                super().__init__(folder, job, agent, task, grab=fake_frames([(1, 2, 3), (90, 90, 90)]), every=0.01)
                made[agent] = self
        with patch.multiple(app, RECORD_DIR=Path(tmp.name), emit=AsyncMock(), servers_for=lambda a: {"studio": {}}), \
                patch.object(app.recorder, "Recording", FakeRec), patch.dict(app.CONFIG, {"record_playtests": True}):
            app.start_recording("scripter", {"id": "J0"})       # builders aren't recorded
            self.assertNotIn("scripter", app.recordings_live)
            app.start_recording("playtester", {"id": "J9", "task": "first minute"})
            await asyncio.sleep(0.05)
            r = app.recordings_live.pop("playtester")
            await app.finish_recording(r, {"status": "ok"})
            items = app.recordings_list()
            self.assertEqual(items[0]["job"], "J9")
            self.assertTrue(items[0]["contact"].startswith("/files/recordings/J9/"))


if __name__ == "__main__":
    unittest.main()
