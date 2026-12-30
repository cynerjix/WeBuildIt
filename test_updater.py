import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import updater


def make_zip(files, top="cynerjix-roblox-agent-village-abc123"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel, data in files.items():
            z.writestr(f"{top}/{rel}", data)
    return buf.getvalue()


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # point the module's state files at the temp folder
        self.old = (updater.STATE_FILE, updater.TOKEN_FILE)
        updater.STATE_FILE = self.root / ".update-state.json"
        updater.TOKEN_FILE = self.root / ".update-token"
        for rel, txt in {"app.py": "old app", "config.json": "MY CONFIG", "workspace/src/game.luau": "my game",
                         "library/mine/sword.rbxm": "my sword", "old_only.py": "remove me",
                         "my_notes.txt": "not ours"}.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt)
        updater.save_state({"sha": "old", "files": ["app.py", "old_only.py"]})

    def tearDown(self):
        updater.STATE_FILE, updater.TOKEN_FILE = self.old
        self.tmp.cleanup()

    def fake(self, zfiles, sha="new"):
        def fetch(url, token, raw=False, timeout=30):
            if "/commits/" in url:
                return {"sha": sha, "commit": {"message": "Add coins\nmore", "committer": {"date": "2026-11-30"}}}
            return make_zip(zfiles)
        return fetch

    def test_check_finds_new_version(self):
        st = updater.check("me/repo", fetch=self.fake({}))
        self.assertTrue(st["available"])
        self.assertEqual(st["message"], "Add coins")

    def test_check_up_to_date(self):
        st = updater.check("me/repo", fetch=self.fake({}, sha="old"))
        self.assertFalse(st["available"])

    def test_check_error_is_friendly(self):
        def boom(*a, **k):
            raise updater.UpdateError("GitHub said no.")
        st = updater.check("me/repo", fetch=boom)
        self.assertIn("GitHub said no", st["error"])
        self.assertFalse(st["available"])

    def test_apply_keeps_your_stuff(self):
        z = {"app.py": "new app", "config.json": "REPO CONFIG", "workspace/src/game.luau": "template game",
             "library/mine/sword.rbxm": "repo sword", "library/starter.json": "{}", "library/installers/tree.lua": "x",
             "__pycache__/app.pyc": "junk"}
        res = updater.apply("me/repo", "new", fetch=self.fake(z), root=self.root)
        r = self.root
        self.assertEqual((r / "app.py").read_text(), "new app")
        self.assertEqual((r / "config.json").read_text(), "MY CONFIG")
        self.assertEqual((r / "workspace/src/game.luau").read_text(), "my game")
        self.assertEqual((r / "library/mine/sword.rbxm").read_text(), "my sword")
        self.assertTrue((r / "library/installers/tree.lua").exists())       # starter library arrives
        self.assertFalse((r / "__pycache__/app.pyc").exists())
        self.assertFalse((r / "old_only.py").exists())                     # removed upstream
        self.assertTrue((r / "my_notes.txt").exists())                     # never ours, never deleted
        self.assertEqual((r / res["backup"] / "app.py").read_text(), "old app")
        self.assertEqual(updater.load_state()["sha"], "new")
        self.assertIn("app.py", res["changed"])

    def test_launcher_is_staged_not_swapped(self):
        (self.root / "start.bat").write_text("old launcher")
        updater.apply("me/repo", "new", fetch=self.fake({"app.py": "x", "start.bat": "new launcher"}), root=self.root)
        self.assertEqual((self.root / "start.bat").read_text(), "old launcher")
        self.assertEqual((self.root / "start.bat.next").read_text(), "new launcher")

    def test_apply_refuses_wrong_zip(self):
        with self.assertRaises(updater.UpdateError):
            updater.apply("me/repo", "new", fetch=self.fake({"readme.md": "hi"}), root=self.root)
        self.assertEqual((self.root / "app.py").read_text(), "old app")

    def test_bad_paths_skipped(self):
        files = updater.files_in_zip(make_zip({"../evil.py": "x", "ok.py": "y"}))
        self.assertEqual(list(files), ["ok.py"])

    def test_token(self):
        with self.assertRaises(updater.UpdateError):
            updater.set_token("hello")
        updater.set_token("github_pat_abc")
        self.assertEqual(updater.get_token(), "github_pat_abc")
        updater.set_token("")
        self.assertEqual(updater.get_token(), "")

    def test_protected(self):
        for p in ["config.json", "workspace/x", "games/a/b", ".venv/x", "lib/__pycache__/a.pyc", "library/mine/a"]:
            self.assertTrue(updater.is_protected(p), p)
        for p in ["app.py", "library/starter.json", "static/village.js"]:
            self.assertFalse(updater.is_protected(p), p)


class StarterLibraryTests(unittest.TestCase):
    def test_starter_and_mine(self):
        import library
        root = Path(__file__).parent
        items = library.starter_items(root)
        ids = {i["id"] for i in items}
        self.assertIn("spinning-coin", ids)
        self.assertTrue(all(i["source"] == "starter" for i in items))
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            (r / "library/mine").mkdir(parents=True)
            (r / "library/mine/boat.rbxm").write_text("x")
            (r / "library/mine/notes.txt").write_text("x")
            self.assertEqual([i["id"] for i in library.mine_items(r)], ["boat.rbxm"])


if __name__ == "__main__":
    unittest.main()
