"""Usage bar: shows the real Claude plan limit Claude reports (closest window wins, reset windows drop out)."""
import time
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import app


def info(status="allowed", kind="five_hour", used=None, resets_in=3600):
    return NS(status=status, rate_limit_type=kind, utilization=used, resets_at=int(time.time() + resets_in))


class UsageTests(unittest.TestCase):
    def setUp(self):
        self.p1 = patch.dict(app.usage, {"log": [], "limit_hit": None, "plan": {}})
        self.p2 = patch.object(app, "save_session", lambda: None)
        self.p1.start(); self.p2.start()

    def tearDown(self):
        self.p2.stop(); self.p1.stop()

    def test_no_info_yet(self):
        self.assertIsNone(app.usage_status()["plan"])

    def test_percent_and_closest_window(self):
        app.note_plan_limit(info(used=0.2))
        app.note_plan_limit(info(kind="seven_day", used=0.55, resets_in=86400 * 3))
        p = app.usage_status()["plan"]
        self.assertEqual((p["window"], p["used"]), ("weekly", 55.0))
        app.note_plan_limit(info(status="allowed_warning", used=0.9))
        self.assertEqual(app.usage_status()["plan"]["window"], "5-hour")

    def test_rejected_and_reset(self):
        app.note_plan_limit(info(status="rejected", used=1.0))
        s = app.usage_status()
        self.assertEqual(s["plan"]["status"], "rejected")
        self.assertIn("limit reached", s["limit_hit"]["text"])
        app.usage["plan"]["five_hour"]["resets_at"] = time.time() - 1
        self.assertIsNone(app.usage_status()["plan"])
        app.add_usage(0.1, "claude")   # a job worked again
        self.assertIsNone(app.usage_status()["limit_hit"])

    def test_no_dollar_budget_in_status(self):
        self.assertNotIn("limit_usd", app.usage_status())


if __name__ == "__main__":
    unittest.main()
