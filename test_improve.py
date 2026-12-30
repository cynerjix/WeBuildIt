"""Self-improvement loop: run log -> issues -> rules -> next job. No AI: the Librarian and the engine are fakes."""
import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import improve
import knowledge as K

REVIEW_ANSWER = """Here are the rules.
```json
{"rules": [{"agent": "scripter", "rule": "Run run_checks before saying DONE", "why": "2 jobs failed the logic gate after DONE",
            "signature": "SIG", "replaces": ""},
           {"agent": "hacker", "rule": "Read vault/project.md once per job", "why": "re-reading wasted tokens", "signature": "x"}],
 "retire": []}
```"""


def run(agent, status="ok", **kw):
    return {"id": kw.pop("id", "J" + str(time.time_ns())[-8:]), "agent": agent, "status": status, "ended": kw.pop("ended", time.time()),
            "task": kw.pop("task", "do a thing"), **kw}


class UnitTests(unittest.TestCase):
    def test_signature_ignores_ids_numbers_paths(self):
        self.assertEqual(improve.signature("Remote 'Buy42' missing in /src/shared/Remotes.luau (K1a2b3c4d)"),
                         improve.signature("Remote 'Buy7' missing in /src/x/Remotes.luau (Kffff0000aa)"))

    def test_find_issues_covers_failures_waste_circles_corrections_reviews(self):
        runs = [run("scripter", "failed", error="Logic tests blocked completion: CoinService.spec failed")]
        runs += [run("ui", cost=0.02, tokens=8000) for _ in range(5)] + [run("ui", cost=0.40, tokens=90000, tools=60)]
        runs += [run("vfx", repeats=[["Read vault/project.md", 6]])]
        runs += [run("modeler", correction="no, the door is still too small", corrects_task="build the shop")]
        runs += [run("ui", notes=["critic said FIX: buttons under the jump button"])]
        runs += [run("sound", tool_errors=["File not found: sounds/x.ogg"])]
        kinds = {(i["agent"], i["kind"]) for i in improve.find_issues(runs)}
        for k in [("scripter", "failure"), ("ui", "waste"), ("vfx", "circles"), ("modeler", "correction"),
                  ("ui", "review"), ("sound", "tool_error")]:
            self.assertIn(k, kinds)
        self.assertNotIn(("ui", "failure"), kinds)

    def test_correction_detection(self):
        self.assertTrue(improve.is_correction("no, that's not what I asked"))
        self.assertTrue(improve.is_correction("it still doesn't work"))
        self.assertFalse(improve.is_correction("make a shop with 3 items"))

    def test_group_and_rule_checks(self):
        issues = improve.find_issues([run("scripter", "failed", error="Remote Buy missing", ended=100 + i) for i in range(3)])
        g = improve.group(issues)
        self.assertEqual(g[0]["count"], 3)
        rule = {"id": "Kr1", "summary": "Add remotes first", "created": 100.5, "fields": {"agent": "scripter", "signature": g[0]["sig"]},
                "usage": []}
        bad = improve.rule_checks([rule], issues)
        self.assertEqual(bad[0]["repeats"], 2)          # only the 2 after the rule existed count
        ok_rule = dict(rule, created=999)
        self.assertEqual(improve.rule_checks([ok_rule], issues), [])
        flagged = dict(ok_rule, usage=[{"kind": "failed", "note": "wrong for UI remotes"}])
        self.assertEqual(improve.rule_checks([flagged], issues)[0]["flags"], ["wrong for UI remotes"])

    def test_pick_rules_own_first_and_budget(self):
        rules = [{"id": f"K{i}", "summary": "x" * 100, "fields": {"agent": "team"}} for i in range(20)]
        rules.append({"id": "Kmine", "summary": "mine", "fields": {"agent": "ui"}})
        text, ids = improve.pick_rules(rules, "ui", budget=400)
        self.assertEqual(ids[0], "Kmine")
        self.assertLessEqual(len(text), 400)
        self.assertNotIn("Kmine", improve.pick_rules(rules, "vfx")[1])

    def test_parse_review_is_strict(self):
        out, err = improve.parse_review(REVIEW_ANSWER, {"scripter", "ui"})
        self.assertEqual(err, "")
        self.assertEqual([r["agent"] for r in out["rules"]], ["scripter", "team"])   # unknown helper -> team
        self.assertIsNone(improve.parse_review("no json here", set())[0])

    def test_runlog_survives_a_broken_line(self):
        with tempfile.TemporaryDirectory() as d:
            log = improve.RunLog(Path(d))
            log.append(run("ui"))
            with next(Path(d).glob("runs-*.jsonl")).open("a") as fh:
                fh.write('{"half a line\n')
            log.append(run("vfx"))
            self.assertEqual([r["agent"] for r in log.read()], ["ui", "vfx"])


class AppLoopTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.lib = K.Library(root / "knowledge")
        self.runs = improve.RunLog(root / "knowledge" / "runs")
        self.ws = root / "ws"
        (self.ws / "vault").mkdir(parents=True)
        self.asked = []

        async def fake_ask(aid, text, source="user"):
            self.asked.append((aid, text))
            return REVIEW_ANSWER.replace("SIG", self.sig)
        self.sig = ""
        for p in (patch.multiple(app, KB=self.lib, RUNS=self.runs, WORKSPACE=self.ws, emit=AsyncMock(), ask=fake_ask,
                                 kb_game=lambda: "g", kb_event=AsyncMock()),
                  patch.dict(app.CONFIG, {"self_improve": True})):
            p.start()
            self.addCleanup(p.stop)
        app.pending_corrections.clear()

    async def test_clean_week_uses_no_ai(self):
        self.runs.append(run("ui"))
        res = await app.run_review("test")
        self.assertIn("no AI", res["reason"])
        self.assertEqual(self.asked, [])
        self.assertGreater(self.runs.state()["last_review"], 0)

    async def test_review_writes_rules_files_and_claude_md_then_jobs_get_them(self):
        for _ in range(2):
            self.runs.append(run("scripter", "failed", error="Logic tests blocked completion: CoinService.spec failed"))
        self.sig = improve.group(improve.find_issues(self.runs.read()))[0]["sig"]
        res = await app.run_review("test")
        self.assertEqual(len(self.asked), 1)
        self.assertIn("CoinService.spec failed", self.asked[0][1])           # evidence went in
        self.assertEqual(res["report"]["added"], 2)
        rules = self.lib.rules()
        self.assertEqual({(r["fields"]["agent"], r["kind"]) for r in rules}, {("scripter", "rule"), ("team", "rule")})
        self.assertIn("Run run_checks before saying DONE", (self.ws / "vault/rules/scripter.md").read_text())
        self.assertTrue((self.ws / "vault/rules/team.md").exists())
        claude = (self.ws / "CLAUDE.md").read_text()
        self.assertIn("vault/rules/", claude)
        text, ids = app.learned_rules_for("scripter")
        self.assertIn("Run run_checks before saying DONE", text)
        self.assertIn("Read vault/project.md once per job", text)             # team rule too
        self.assertNotIn("run_checks", app.learned_rules_for("ui")[0])         # not someone else's rule
        # rules don't leak into the knowledge packet (no double tokens)
        self.assertNotIn("run_checks before", self.lib.packet("run checks before done", "scripter")[0])
        # a second review with nothing new doesn't duplicate the CLAUDE.md line
        self.runs.append(run("ui"))
        await app.run_review("test")
        self.assertEqual((self.ws / "CLAUDE.md").read_text().count(app.CLAUDE_MD_MARK), 1)
        # you reject a rule in the library -> no helper gets it any more
        rid = next(r["id"] for r in rules if r["fields"]["agent"] == "scripter")
        self.lib.update(rid, {"approval": "rejected"}, "user:Neo")
        self.assertNotIn("run_checks", app.learned_rules_for("scripter")[0])

    async def test_rule_that_did_not_work_is_sent_back_to_be_fixed(self):
        self.runs.append(run("scripter", "failed", error="Remote Buy missing", ended=time.time() - 100))
        self.sig = improve.group(improve.find_issues(self.runs.read()))[0]["sig"]
        await app.run_review("test")
        rid = next(r["id"] for r in self.lib.rules() if r["fields"]["agent"] == "scripter")
        self.runs.append(run("scripter", "failed", error="Remote Buy missing", ended=time.time() + 5))   # same mistake again
        self.asked.clear()
        st = self.runs.state()
        st["last_review"] = time.time() - 50
        self.runs.save_state(st)
        await app.run_review("test")
        self.assertIn("did NOT work", self.asked[0][1])
        self.assertIn(rid, self.asked[0][1].split("did NOT work")[1])

    async def test_real_job_path_logs_runs_injects_rules_and_spots_corrections(self):
        """run_agent with a fake Codex engine: the record, the rules in the prompt, a later correction"""
        self.lib.add({"title": "Check remotes first", "summary": "Check Remotes.luau before adding a remote", "category": "rules",
                      "kind": "rule", "scope": "agent", "scope_agent": "scripter", "fields": {"agent": "scripter"}}, "librarian")
        seen = []

        async def fake_codex(aid, text, depth, model=None):
            seen.append(text)
            for _ in range(4):
                app.track_call(aid, "shell", "cat vault/project.md")
            app.run_track[aid]["tokens"] += 12345
            return "DONE: added coins", False
        fakes = dict(engine_of=lambda a: "codex", run_codex=fake_codex, logic_gate=AsyncMock(return_value=""),
                     job_budget=lambda a, e: ({"reserved": 0, "spent": 0}, 0, ""), reserve_helper_job=lambda a: "",
                     wait_for_studio=AsyncMock(), take_slot=AsyncMock(), give_slot=AsyncMock(), exclusive_for=lambda a: [],
                     model_for=lambda *a: "", set_status=AsyncMock(), push_board=AsyncMock(), save_session=lambda: None,
                     kb_packet_for=lambda a, t: "", log=lambda *a, **k: None)
        with patch.multiple(app, **fakes):
            await app.run_agent("scripter", "add coins")
            self.assertIn("Check Remotes.luau before adding a remote", seen[0])   # rule given at job start
            rec = self.runs.read()[-1]
            self.assertEqual((rec["agent"], rec["status"], rec["engine"], rec["tokens"]), ("scripter", "ok", "codex", 12345))
            self.assertEqual(rec["repeats"][0][1], 4)
            app.note_possible_correction("scripter", "no, the coins don't save, that's wrong")
            await app.run_agent("scripter", "no, the coins don't save, that's wrong")
            rec2 = self.runs.read()[-1]
            self.assertEqual(rec2["corrects"], rec["id"])
            kinds = {i["kind"] for i in improve.find_issues(self.runs.read())}
            self.assertTrue({"circles", "correction"} <= kinds)
        app.waiting["scripter"] = 0


if __name__ == "__main__":
    unittest.main()
