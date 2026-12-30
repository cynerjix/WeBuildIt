"""gamestats with a fake Roblox API (this sandbox can't reach roblox.com; the request shapes follow Roblox's docs)."""
import tempfile
import time
import unittest
from pathlib import Path

import gamestats as G


class FakeRoblox:
    def __init__(self, polls=1, deny=False):
        self.calls, self.polls, self.deny = [], polls, deny

    def __call__(self, url, data=None, headers=None):
        self.calls.append((url, data, headers))
        if "/universes/v1/places/" in url:
            return 200, {"universeId": 999}
        if "games/votes" in url:
            return 200, {"data": [{"upVotes": 90, "downVotes": 10}]}
        if "games.roblox.com/v1/games" in url:
            return 200, {"data": [{"name": "Test Obby", "visits": 5000 + len(self.calls), "playing": 12, "favoritedCount": 40}]}
        if "analytics-query-api" in url:
            if self.deny:
                raise G.StatsError("Roblox said 403: The API key lacks universe.analytics:read")
            if data is not None:
                assert headers["x-api-key"] == "KEY" and data["granularity"] == "OneDay" and data["startTime"].endswith("Z")
                if self.polls:
                    return 202, {"done": False, "path": "v1/universes/999/operations/metrics/op1"}
            pts = [{"time": f"2026-11-{d:02d}T00:00:00Z", "value": 100 + d, "status": "Valid"} for d in range(1, 29)]
            pts.append({"time": "2026-11-29T00:00:00Z", "value": 1, "status": "NotStatisticallySignificant"})
            return 200, {"done": True, "response": {"values": [{"breakdowns": [], "dataPoints": pts}]}}
        raise AssertionError(url)


class GameStatsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = G.Store(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_universe(self):
        f = FakeRoblox()
        self.assertEqual(G.parse_universe("https://www.roblox.com/games/12345/Test-Obby", get=f), 999)
        self.assertEqual(G.parse_universe("u4242", get=f), 4242)
        with self.assertRaises(G.StatsError):
            G.parse_universe("my cool game", get=f)

    def test_metric_polls_and_skips_insignificant_points(self):
        f = FakeRoblox(polls=1)
        out = G.fetch_metric(999, "KEY", "DailyActiveUsers", get=f, sleep=lambda s: None)
        self.assertEqual(out["2026-11-28"], 128)
        self.assertNotIn("2026-11-29", out)
        self.assertTrue(any("operations/metrics/op1" in c[0] for c in f.calls))

    def test_refresh_without_key_is_public_only_and_rate_limited(self):
        f = FakeRoblox()
        d, problems = self.store.refresh(999, "", get=f)
        self.assertEqual(problems, [])
        self.assertEqual(d["public"][-1]["playing"], 12)
        self.assertFalse(any("analytics" in c[0] for c in f.calls))
        n = len(f.calls)
        self.store.refresh(999, "", get=f)          # within 6 h: no new public call
        self.assertEqual(len(f.calls), n)

    def test_bad_key_stops_after_first_metric_and_is_reported(self):
        f = FakeRoblox(deny=True)
        d, problems = self.store.refresh(999, "KEY", get=f, sleep=lambda s: None)
        self.assertEqual(len(problems), 1)
        self.assertIn("universe.analytics:read", problems[0])
        self.assertEqual(sum("analytics" in c[0] for c in f.calls), 1)

    def test_summary_weeks_and_before_after_markers(self):
        now = time.time()
        d = self.store.load(999)
        days = {G.day(now - i * 86400): (200 if i <= 7 else 100) for i in range(1, 15)}
        d["analytics"] = {"DailyActiveUsers": days}
        d["public"] = [{"at": now - 7 * 86400, "visits": 1000, "up": 9, "down": 1}, {"at": now, "visits": 1700, "up": 9, "down": 1}]
        d["markers"] = [{"at": now - 7 * 86400, "text": "Plan finished: streaks"}]
        s = G.summary(d, now)
        m = s["metrics"]["DailyActiveUsers"]
        self.assertEqual((m["this_week"], m["last_week"], m["change_pct"]), (200, 100, 100.0))
        self.assertEqual(s["visits_week"], 700)
        self.assertEqual(s["like_ratio"], 90.0)
        mk = s["markers"][0]
        self.assertEqual((mk["basis"], mk["before"], mk["after"]), ("daily players", 100, 200))

    def test_markers_fall_back_to_visits_per_day(self):
        now = time.time()
        d = {"public": [{"at": now - 3 * 86400 + i * 86400, "visits": 1000 + i * 50} for i in range(4)],
             "markers": [{"at": now - 1.5 * 86400, "text": "x"}]}
        self.assertEqual(G.summary(d, now)["markers"][0]["basis"], "visits per day")


if __name__ == "__main__":
    unittest.main()
