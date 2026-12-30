"""quality loop additions: script-source rules, per-rule counts, rule names in the run log, test tamper check"""
import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import improve
import quality
from roadmap import tamper_check
from roadmap import test_snapshot as snap


class ScriptRulesTests(unittest.TestCase):
    def test_script_has_source_pass_and_small_phone(self):
        s = quality.script({})
        for rule in ("remote_no_validation", "datastore_no_pcall", "busy_loop", "backdoor",
                     "no_bindtoclose", "connect_leak", "deprecated_wait", "LuaSourceContainer"):
            self.assertIn(rule, s)
        self.assertIn("667", s)
        self.assertNotIn("844", s)
        self.assertNotIn("#list >= 80", s)
        for rule in ("remote_no_validation", "datastore_no_pcall", "busy_loop", "backdoor"):
            self.assertIn(rule, quality.BLOCKING)
        for rule in ("no_bindtoclose", "connect_leak", "deprecated_wait"):
            self.assertNotIn(rule, quality.BLOCKING)

    def test_same_phone_as_audit_tool(self):
        tool = Path(__file__).parent / "game-template" / "tools" / "quality_audit.luau"
        self.assertIn(f"Vector2.new({quality.PHONE_W}, {quality.PHONE_H})", tool.read_text())


def audit(errors=(), counts=None):
    d = {"errors": [dict(rule=r, path=p, detail="d") for r, p in errors], "warnings": [], "stats": {}}
    if counts:
        d["counts"] = counts
    return d


class CountTests(unittest.TestCase):
    def test_rising_count_blocks_even_when_list_is_capped(self):
        listed = [("busy_loop", f"S{i}") for i in range(15)]
        before = audit(listed, {"busy_loop": 20})
        after = audit(listed, {"busy_loop": 21})
        errs, _ = quality.new_findings(before, after)
        self.assertEqual([f["rule"] for f in errs], ["busy_loop"])
        self.assertIn("20 -> 21", errs[0]["detail"])

    def test_same_count_no_block(self):
        errs, _ = quality.new_findings(audit([("backdoor", "A")], {"backdoor": 1}), audit([("backdoor", "A")], {"backdoor": 1}))
        self.assertEqual(errs, [])

    def test_someone_elses_new_one_still_not_blamed(self):
        errs, _ = quality.new_findings(audit(), audit([("loose_part", "W.X")]), {"loose_part|W.X"})
        self.assertEqual(errs, [])

    def test_parse_fills_counts(self):
        d = quality.parse('VILLAGE_AUDIT {"errors": [{"rule": "backdoor", "path": "a"}], "warnings": []}')
        self.assertEqual(d["counts"], {"backdoor": 1})


class RuleIssuesTests(unittest.TestCase):
    def test_one_issue_per_quality_rule(self):
        runs = [{"id": "J1", "agent": "scripter", "status": "failed", "ended": time.time(), "task": "coins",
                 "quality": {"errors": 2, "rules": {"busy_loop": 1, "backdoor": 1}}}]
        sigs = {i["sig"] for i in improve.find_issues(runs) if i["kind"] == "quality"}
        self.assertEqual(sigs, {"quality busy_loop", "quality backdoor"})

    def test_correction_words(self):
        for t in ("do it again with red", "use blue instead", "add the missing door", "no worries, add a shop"):
            self.assertFalse(improve.is_correction(t), t)
        self.assertTrue(improve.is_correction("that's wrong"))

    def test_single_correction_not_reviewed(self):
        base = {"agent": "ui", "kind": "correction", "sig": "fix shop", "task": "", "evidence": "", "ended": 0}
        self.assertEqual(improve.group([{**base, "run": "a"}]), [])
        self.assertEqual(improve.group([{**base, "run": "a"}, {**base, "run": "b"}])[0]["count"], 2)

    def test_pick_rules_skips_long_and_demotes_failed(self):
        rules = [{"id": "Klong", "summary": "x" * 500, "fields": {"agent": "ui", "hits": 9}},
                 {"id": "Kbad", "summary": "bad rule", "fields": {"agent": "ui", "hits": 5}, "usage": [{"kind": "failed"}]},
                 {"id": "Kok", "summary": "good rule", "fields": {"agent": "ui", "hits": 1}}]
        _, ids = improve.pick_rules(rules, "ui", budget=100)
        self.assertEqual(ids, ["Kok", "Kbad"])


class TamperTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.ws = Path(d.name)
        (self.ws / "tests").mkdir()
        (self.ws / "tests/game_logic.luau").write_text("assert(a)\nassert(b)\n-- assert(c)\n")
        (self.ws / "tests/extra.luau").write_text("assert(x)\n")

    def test_counts_ignore_comments(self):
        self.assertEqual(snap(self.ws), {"extra.luau": 1, "game_logic.luau": 2})

    def test_deleted_or_fewer_asserts_block(self):
        before = snap(self.ws)
        (self.ws / "tests/game_logic.luau").write_text("assert(a)\n")
        self.assertIn("assertions removed", tamper_check(before, snap(self.ws)))
        (self.ws / "tests/extra.luau").unlink()
        self.assertIn("deleted", tamper_check(before, snap(self.ws)))

    def test_adding_is_fine(self):
        before = snap(self.ws)
        (self.ws / "tests/new.luau").write_text("assert(1)")
        self.assertEqual(tamper_check(before, snap(self.ws)), "")


class TamperGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_gate_blocks_builder_not_tester(self):
        with patch.object(app, "logic_gate", AsyncMock(return_value="")), \
                patch.object(app, "test_snapshot", lambda ws: {}), patch.object(app, "quality_gate", AsyncMock(return_value="")):
            msg = await app.completion_gates("scripter", None, {}, {"game_logic.luau": 3})
            self.assertIn("deleted", msg)
            self.assertEqual(await app.completion_gates("bugtester", None, {}, {"game_logic.luau": 3}), "")


if __name__ == "__main__":
    unittest.main()
