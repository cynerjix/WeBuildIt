"""2D overview numbers: real jobs only, right day, tokens split."""
import time
import unittest
from datetime import date

from fastapi.testclient import TestClient

import app
import improve


class ActivityTests(unittest.TestCase):
    def test_counts_only_real_jobs_per_day(self):
        noon = time.mktime((2026, 12, 28, 12, 0, 0, 0, 0, -1))
        job = lambda **k: {"agent": "ui", "status": "ok", "started": noon - 60, "ended": noon, "cost": .1, "tokens": 30,
                           "token_split": {"input": 10, "cache_read": 20}, **k}
        runs = [job(), job(status="failed"), job(agent="scripter", ended=noon - 86400), job(ended=noon - 40 * 86400),
                {"agent": "ui", "status": "ok", "ended": noon, "notes": ["critic said FIX"]}]
        a = improve.activity(runs, 14, date(2026, 12, 28))
        self.assertEqual((a["today"]["jobs"], a["today"]["failed"], a["today"]["tokens"]), (1, 1, 60))
        self.assertAlmostEqual(a["today"]["cost"], .2)
        self.assertEqual(a["today"]["split"], {"input": 20, "cache_write": 0, "cache_read": 40, "output": 0})
        self.assertEqual(a["yesterday"]["jobs"], 1)
        self.assertEqual((len(a["days"]), a["days"][-1], a["heat"]["ui"][-1], a["heat"]["scripter"][-2]), (14, "2026-12-28", 2, 1))

    def test_empty_log(self):
        a = improve.activity([])
        self.assertEqual((a["today"]["jobs"], a["heat"]), (0, {}))

    def test_flat_cursor_reaches_other_people(self):
        with TestClient(app.app) as c, c.websocket_connect("/ws") as one, c.websocket_connect("/ws") as two:
            one.send_json({"type": "pos", "pos": {"flat": ["bad"]}})   # ignored, doesn't break the connection
            one.send_json({"type": "pos", "pos": {"flat": [12, 1e9]}})
            for _ in range(60):
                m = two.receive_json()
                if m["type"] == "pos":
                    break
            self.assertEqual(m["pos"], {"flat": [12.0, 9999.0]})


if __name__ == "__main__":
    unittest.main()
