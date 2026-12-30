"""Weekly digest: pure formatting + the app gathering real data (no AI)."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import digest
import improve
import knowledge as K


class DigestTests(unittest.TestCase):
    def test_build_sections_and_week_over_week(self):
        now = time.time()
        d = digest.build({"since": now - 7 * 86400, "until": now,
                          "done": [{"title": f"task {i}", "owner": "scripter"} for i in range(5)] + [{"title": "shop UI", "owner": "ui"}],
                          "metrics": {"scripter": {"jobs": 10, "failed": 1, "corrected": 1, "cost": 0.5, "tokens": 50000}},
                          "previous": {"scripter": {"jobs": 8, "failed": 2, "corrected": 0, "cost": 0.4, "tokens": 60000}},
                          "reviews": [{"added": 2, "fixed": 1, "retired": 0}], "rules_in_force": 3, "library_new": 12,
                          "recordings": 2, "waiting": ["❓ UI asks: blue or green?"],
                          "game": {"name": "Obby", "linked": True, "summary": {"latest": {"playing": 40}, "visits_week": 900, "metrics": {
                              "DailyActiveUsers": {"label": "Daily players", "unit": "", "this_week": 120, "change_pct": 20.0}}}}},
                         {"scripter": "Scripter", "ui": "UI Builder"}, now)
        heads = [h for h, _ in d["sections"]]
        self.assertEqual(heads[0], "✅ Done")
        self.assertIn("⏳ Waiting on you", heads)
        self.assertIn("6 tasks finished", d["text"])
        self.assertIn("**Scripter**: task 0; task 1; task 2 (+2 more)", d["text"])
        self.assertIn("▲ 25% vs the week before", d["text"])      # 10 jobs vs 8
        self.assertIn("2 new rules, 1 fixed", d["text"])
        self.assertIn("Daily players: 120 (▲ 20.0%)", d["text"])
        self.assertIn("blue or green", d["text"])

    def test_empty_week_is_friendly(self):
        now = time.time()
        d = digest.build({"since": now - 7 * 86400, "until": now, "game": {"linked": False}}, {}, now)
        self.assertIn("No tasks finished", d["text"])
        self.assertIn("Nothing. 🎉", d["text"])
        self.assertIn("Not linked yet", d["text"])


class AppDigestTests(unittest.IsolatedAsyncioTestCase):
    async def test_gathers_real_data_saves_and_notifies_listeners(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        runs = improve.RunLog(root / "runs")
        runs.append({"id": "J1", "agent": "scripter", "status": "failed", "ended": time.time(), "tokens": 1000})
        got = []

        async def listener(d):
            got.append(d)
        with patch.multiple(app, KB=K.Library(root / "k"), RUNS=runs, DIGEST_DIR=root / "digests", RECORD_DIR=root / "rec",
                            emit=AsyncMock(), board=[{"title": "coins", "owner": "scripter", "status": "done", "updated": time.time()}],
                            questions=[], plan={}, game_universe=lambda *a: 0), \
                patch.object(app, "digest_listeners", [listener]):
            d = await app.send_digest("test")
        self.assertIn("1 task finished", d["text"])
        self.assertIn("1 failed (100%)", d["text"])
        self.assertEqual(got[0]["title"], d["title"])
        self.assertEqual(len(list((root / "digests").glob("digest-*.md"))), 1)


if __name__ == "__main__":
    unittest.main()
