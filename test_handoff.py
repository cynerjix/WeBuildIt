"""Claude Design handoff import: safe unzip, summary, planner prompt, and the /handoff endpoint."""
import base64
import io
import json
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import handoff


def make_zip(files, links=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, body in files.items():
            z.writestr(name, body)
        for name in links:
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "/etc/passwd")
    return buf.getvalue()


GOOD = {"handoff_pantano/README.md": "# Rules\nHop-only movement: stop when landing.",
        "handoff_pantano/CONTEXTO.md": "context", "handoff_pantano/PetRig_v2.json": json.dumps({"joints": []}),
        "handoff_pantano/models/frog.glb": b"glb", "handoff_pantano/shots/frog.png": b"png",
        "handoff_pantano/Pantano Prototipo.html": "<html></html>", "handoff_pantano/run.exe": b"MZ"}


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.dest = Path(tempfile.mkdtemp()) / "h"
        self.dest.mkdir()

    def test_extract_and_summary(self):
        files, skipped = handoff.extract(make_zip(GOOD), self.dest)
        self.assertNotIn("handoff_pantano/run.exe", files)
        self.assertIn("handoff_pantano/run.exe", skipped)
        s = handoff.summarize(self.dest, files)
        g = s["groups"]
        self.assertEqual(len(g["readme"]), 1)
        self.assertEqual(len(g["rig"]), 1)
        self.assertEqual(len(g["model"]), 1)
        self.assertEqual(len(g["context"]), 1)
        self.assertIn("Hop-only", s["readme"])
        p = handoff.planner_prompt("handoffs/x", s)
        self.assertIn("MANDATORY", p)
        self.assertIn("handoffs/x/handoff_pantano/PetRig_v2.json", p)

    def test_unsafe_paths_and_links_are_skipped(self):
        data = make_zip({"../evil.md": "x", "/abs.md": "x", "C:/win.md": "x", "__MACOSX/._a.md": "x",
                         ".hidden/a.md": "x", "ok/README.md": "fine"}, links=["ok/link.md"])
        files, skipped = handoff.extract(data, self.dest)
        self.assertEqual(files, ["ok/README.md"])
        self.assertFalse((self.dest.parent / "evil.md").exists())
        self.assertEqual(len(skipped), 6)

    def test_rejects(self):
        with self.assertRaises(handoff.HandoffError):
            handoff.extract(b"not a zip", self.dest)
        with self.assertRaises(handoff.HandoffError):
            handoff.extract(make_zip({"a.exe": b"x"}), self.dest)
        with patch.object(handoff, "MAX_FILES", 2):
            with self.assertRaises(handoff.HandoffError):
                handoff.extract(make_zip({"a.md": "1", "b.md": "2", "c.md": "3"}), self.dest)
        with patch.object(handoff, "MAX_ONE", 4):
            with self.assertRaises(handoff.HandoffError):
                handoff.extract(make_zip({"a.md": "123456"}), self.dest)

    def test_endpoint(self):
        import app
        from fastapi.testclient import TestClient
        ws = Path(tempfile.mkdtemp())
        with patch.object(app, "WORKSPACE", ws), patch.object(app, "role_of", lambda c: "editor"), \
                patch.object(app, "active_plan", lambda: None), patch.object(app, "run_agent", AsyncMock()) as ra, \
                patch.object(app, "reference_busy", False):
            c = TestClient(app.app)
            r = c.post("/handoff", json={"name": "handoff_pantano.zip", "data": base64.b64encode(make_zip(GOOD)).decode()})
            self.assertEqual(r.status_code, 200, r.text)
            body = r.json()
            self.assertEqual((body["models"], body["rigs"], body["readme"]), (1, 1, True))
            self.assertTrue((ws / body["path"] / "handoff_pantano" / "README.md").is_file())
            self.assertEqual(ra.await_args.args[0], "planner")
            app.reference_busy = False
            bad = c.post("/handoff", json={"name": "x.png", "data": ""})
            self.assertEqual(bad.status_code, 400)
        with patch.object(app, "role_of", lambda c: "viewer"):
            self.assertEqual(TestClient(app.app).post("/handoff", json={}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
