"""Vault finder: scoring, adding, removing, and that only the owner can say yes. No network: repos are made on the spot."""
import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import shelf
import vaults

sys.path.insert(0, str(Path(__file__).parent / "tools"))
import build_reference_shelf as builder  # noqa: E402
import vault_score  # noqa: E402

MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n"
TOPICS = "slash dash jump parry block dodge throw spin".split()


def good(topic, n):
    return (f"# {topic.title()} timing\n\nWe tested the {topic} with {n + 12} players on a phone and measured each phase. Avoid: a wind-up under 0.{n + 1} s, because it reads "
            f"as lag.\n\n## Numbers\n" + "\n".join(f"- {topic} step {i}: {i * 7 + n} studs in 0.{i}{n} s, then {i + n} frames of hold at {i * 9 + 11}% size, so the {topic} {w} reads."
                                                   for i, w in enumerate("windup release contact follow recover settle rest loop cancel buffer trail camera".split() * 3)) +
            f"\n\n## Common mistakes\nThe {topic} drifts because the root moves late. Source: https://devforum.roblox.com/t/{topic}-timing-notes/1234{n}\n")


def bad(topic, n):
    return f"# {topic.title()}\n\n" + f"{topic} is a very important part of any game. Placeholder, not tested yet. TODO add more about {topic} later. " * 9


def repo(d, name, files):
    r = Path(d) / name
    r.mkdir(parents=True)
    for k, v in files.items():
        p = r / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v, encoding="utf-8")
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(r)] + c, check=True, capture_output=True)
    return r


class VaultTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.repos = {"a/good": repo(self.d, "good", {"LICENSE": MIT, **{f"notes/{t}.md": good(t, i) for i, t in enumerate(TOPICS)}}),
                      "a/bad": repo(self.d, "bad", {"LICENSE": MIT, **{f"{t}.md": bad(t, i) for i, t in enumerate(TOPICS)}}),
                      "a/nolicense": repo(self.d, "nolicense", {f"{t}.md": good(t, i) for i, t in enumerate(TOPICS)})}
        self.mine, self.shipped = self.d / "mine", self.d / "shipped"
        self.shipped.mkdir()
        (self.shipped / "index.json").write_text('{"sources": []}')
        p = patch.object(vault_score, "shelf_shingles", lambda *a: [])
        p.start()
        self.addCleanup(p.stop)

    def fetch(self, r, dest):
        return self.repos[r]

    def add(self, r):
        return vaults.add(r, self.mine, self.shipped, self.fetch)

    def test_good_beats_bad_and_licenses_count(self):
        g, b, n = (vaults.score(r, self.fetch) for r in ("a/good", "a/bad", "a/nolicense"))
        self.assertGreaterEqual(g["score"], vaults.MIN_SCORE)
        self.assertLess(b["score"], 40)
        self.assertEqual((g["may_ship"], n["may_ship"]), (True, False))
        self.assertIn("license!", n["verdict"])
        self.assertEqual(vaults.score("a/gone", self.fetch)["verdict"], "failed")

    def test_licenses(self):
        for text, ok in ((MIT, True), ("Creative Commons Attribution 4.0 International", True), ("CC0 1.0 Universal", True),
                         ("Attribution-NonCommercial 4.0 (CC BY-NC 4.0)", False), ("GNU GENERAL PUBLIC LICENSE", False),
                         (MIT + "\nFolder x: CC BY-NC 4.0", False), ("All rights reserved.", False), ("do what you like", False)):
            self.assertEqual(vault_score.license_of([("LICENSE", text)])[1], ok, text[:40])
        self.assertEqual(vault_score.license_of([]), ("none", False))

    def test_copies_and_danger_show(self):
        files = vault_score.read_repo(self.repos["a/good"])
        clean = vault_score.score(files, [])
        copied = vault_score.score(files, [builder.shingles(builder.clean_md(good(t, i))) for i, t in enumerate(TOPICS)])
        self.assertLess(copied["score"], clean["score"] - 20)
        evil = vault_score.score(files + [("x.luau", "require(1234567890)")], [])
        self.assertIn("backdoor", evil["danger"][0])

    def test_small_edits_dont_hide_a_copy(self):
        a = good("slash", 1)
        b = "New intro line here. " + a.replace("step 3", "phase three").replace("camera", "cam")
        x, y = builder.shingles(a), builder.shingles(b)
        self.assertGreater(len(x & y) / len(x), 0.6)

    def test_add_search_remove(self):
        ok, msg = self.add("a/good")
        self.assertTrue(ok, msg)
        s = shelf.Shelf(self.shipped, self.d / "r.db", self.mine)
        self.addCleanup(s.close)
        hit = s.search("parry timing frames of hold", "vfx")[0]
        self.assertIn("Parry", hit["title"])
        self.assertIn("a/good", s.read(hit["id"]))
        self.assertTrue(self.add("a/good")[0])                                 # again = refreshed, not doubled
        idx = vaults.load_index(self.mine)["sources"]
        self.assertEqual(len(idx), 1)
        self.assertTrue(vaults.remove(idx[0]["file"], self.mine)[0])
        s.reload()
        self.assertEqual(s.search("parry timing frames of hold"), [])
        self.assertFalse(vaults.remove("../../config.json", self.mine)[0])

    def test_weak_and_unlicensed_are_refused(self):
        for r in ("a/bad", "a/nolicense", "a/gone"):
            self.assertFalse(self.add(r)[0], r)
        self.assertFalse((self.mine / "index.json").exists())

    def test_names(self):
        self.assertEqual(vaults.clean_repo("https://github.com/lihfolk-cy/v2-vault/tree/main?x=1"), "lihfolk-cy/v2-vault")
        self.assertEqual(vaults.clean_repo("a/b.git"), "a/b")
        for bad_name in ("", None, "x", "https://evil.example/a/b", "--upload-pack=x/y", "a/b c", "../x/y"):
            self.assertEqual(vaults.clean_repo(bad_name), "", bad_name)

    def test_weak_notes_rule(self):
        long = "The slash holds for 0.2 s before contact. " * 40
        self.assertEqual(builder.weak("Slash", long, "note"), "")
        self.assertEqual(builder.weak("Animation Start Here", long, "note"), "only an index")
        self.assertEqual(builder.weak("Slash", "short", "note"), "too thin")
        self.assertEqual(builder.weak("Slash", long + "This is untested. " * 12, "note"), "mostly unverified")


class AppVaultTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.qs = []
        self.added = []
        for p in (patch.object(app, "questions", self.qs), patch.object(app, "save_questions", lambda: None), patch.object(app, "emit", AsyncMock()),
                  patch.object(app, "push_questions", AsyncMock()), patch.object(app, "vault_add", lambda r: (self.added.append(r), (True, "Added."))[1]),
                  patch.object(vaults, "score", self.score)):
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def score(r, fetch=None):
        return {"repo": r, "score": 75 if "good" in r.lower() else 30, "verdict": "read it", "license": "MIT", "may_ship": True, "notes": 9, "why": ["x"], "danger": []}

    async def test_only_the_owner_adds(self):
        self.assertIn("75/100", await app.vault_tool("scout", "score", {"repos": ["a/bad", "a/good", "nope"]}))
        self.assertIn("Not good enough", await app.vault_tool("scout", "suggest", {"repo": "a/bad", "why": "x"}))
        self.assertIn("Asked the user", await app.vault_tool("scout", "suggest", {"repo": "a/good", "why": "more VFX"}))
        self.assertIn("already suggested", await app.vault_tool("scout", "suggest", {"repo": "A/Good", "why": "more VFX"}))
        q = self.qs[0]
        await app.answer_question(q, "Add it", "👑 Director (autopilot)")
        self.assertEqual((q["status"], self.added), ("open", []))
        await app.answer_question(q, "Add it", "Neo")
        self.assertEqual((q["status"], self.added), ("answered", ["a/good"]))

    async def test_skip_adds_nothing(self):
        await app.vault_tool("scout", "suggest", {"repo": "a/good", "why": ""})
        await app.answer_question(self.qs[0], "Skip", "Neo")
        self.assertEqual(self.added, [])

    def test_wired_up(self):
        self.assertIn("vault-finder", app.AGENTS["scout"]["skills"])
        self.assertTrue({"dash_vault_try", "dash_vault_remove"} <= app.EDITOR_ONLY)
        self.assertTrue((app.ROOT / "workspace/.claude/skills/vault-finder/SKILL.md").exists())
        idx = json.loads((app.ROOT / "library/reference/index.json").read_text(encoding="utf-8"))["sources"]
        self.assertFalse(any(s["file"].startswith("my") for s in idx))        # "my..." marks vaults the owner added


if __name__ == "__main__":
    unittest.main()
