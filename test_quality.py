"""Build quality: the Studio check (before/after, attribution), done-when acceptance checks and fix rounds.
Studio itself is faked (the Luau is syntax-checked with StyLua when available; it can't run here)."""
import asyncio
import json
import shutil
import subprocess
import unittest
from unittest.mock import AsyncMock, patch

import app
import quality


def audit(errors=(), warnings=(), parts=10):
    return {"errors": [dict(rule=r, path=p, detail="d") for r, p in errors],
            "warnings": [dict(rule=r, path=p, detail="d") for r, p in warnings], "stats": {"parts": parts}}


class QualityUnitTests(unittest.TestCase):
    def test_script_carries_style_and_is_valid_luau(self):
        s = quality.script({"colors": ["#112233"], "materials": ["Wood"], "secret": "x"})
        self.assertIn('"#112233"', s)
        self.assertNotIn("secret", s)
        if shutil.which("stylua"):
            r = subprocess.run(["stylua", "--syntax", "Luau", "-"], input=s, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_parse(self):
        out = "some log\nVILLAGE_AUDIT " + json.dumps(audit([("loose_part", "Workspace.Crate")])) + "\n"
        self.assertEqual(quality.parse(out)["errors"][0]["path"], "Workspace.Crate")
        self.assertIsNone(quality.parse("Script error: attempt to index nil"))

    def test_parse_reads_tools_that_wrap_prints_in_json(self):
        line = "VILLAGE_AUDIT " + json.dumps(audit([("loose_part", "Workspace.Crate")]))
        for text in (json.dumps({"ok": True, "output": ["hello", line]}), "Result:\n" + json.dumps([{"text": line}]), line + "\ntrailing {text}"):
            self.assertEqual(quality.parse(text)["errors"][0]["path"], "Workspace.Crate")

    def test_only_new_problems_and_not_someone_elses(self):
        before = audit([("loose_part", "Workspace.Old")])
        after = audit([("loose_part", "Workspace.Old"), ("loose_part", "Workspace.NewCrate"), ("duplicate_part", "Workspace.Wall2"),
                       ("loose_part", "Workspace.ScripterThing")], [("small_tap_target", "StarterGui.Shop.Buy")])
        errs, warns = quality.new_findings(before, after, {"loose_part|Workspace.ScripterThing"})
        self.assertEqual({f["path"] for f in errs}, {"Workspace.NewCrate", "Workspace.Wall2"})
        self.assertEqual([f["rule"] for f in warns], ["small_tap_target"])
        text = quality.describe(errs, warns)
        self.assertIn("Must fix", text)
        self.assertIn("Only fix what you made", text)

    def test_advice_never_blocks(self):
        errs, warns = quality.new_findings(audit(), audit([], [("off_palette_color", "Workspace.Box")]))
        self.assertEqual(errs, [])
        self.assertEqual(len(warns), 1)


class QualityGateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.reported = set()
        for p in (patch.object(app, "quality_reported", self.reported), patch.dict(app.CONFIG, {"quality_checks": True}),
                  patch.object(app, "studio_server", lambda: {"command": "x"}), patch.dict(app.studio_gate, {"ok": True})):
            p.start()
            self.addCleanup(p.stop)

    def test_who_gets_checked(self):
        self.assertTrue(app.quality_on_for("modeler", "T1"))
        self.assertFalse(app.quality_on_for("modeler", ""))           # chats aren't checked, board tasks are
        self.assertFalse(app.quality_on_for("director", "T1"))
        with patch.dict(app.studio_gate, {"ok": False}):
            self.assertFalse(app.quality_on_for("modeler", "T1"))

    async def test_code_tests_only_judge_jobs_that_changed_code(self):
        gate = AsyncMock(return_value="Luau CLI missing")
        with patch.object(app, "logic_gate", gate), patch.object(app, "quality_gate", AsyncMock(return_value="")), \
                patch.dict(app.run_track, {"planner": {"code": app.code_state()}}):
            self.assertEqual(await app.completion_gates("planner", None, {}), "")
            app.run_track["planner"]["code"] = 1       # something in src/ or tests/ changed during the job
            self.assertIn("Luau CLI missing", await app.completion_gates("planner", None, {}))
            app.run_track.pop("planner")               # nothing known: be strict
            self.assertIn("Luau CLI missing", await app.completion_gates("planner", None, {}))
        self.assertEqual(gate.await_count, 2)

    async def test_gate_blocks_new_must_fix_and_remembers_whose(self):
        rec = {}
        with patch.object(app, "run_audit", AsyncMock(return_value=audit([("loose_part", "Workspace.Crate")]))), \
                patch.object(app, "log", lambda *a, **k: None):
            msg = await app.quality_gate("modeler", audit(), rec)
            self.assertIn("Workspace.Crate", msg)
            self.assertIn("loose_part|Workspace.Crate", self.reported)
            self.assertEqual(rec["quality"]["errors"], 1)
            # a parallel helper finishing later isn't blamed for the same crate
            self.assertEqual(await app.quality_gate("ui", audit(), {}), "")

    async def test_studio_closed_never_blocks(self):
        with patch.object(app, "run_audit", AsyncMock(return_value=None)):
            self.assertEqual(await app.quality_gate("modeler", audit(), {}), "")
        self.assertEqual(await app.quality_gate("modeler", None, {}), "")

    async def test_completion_gates_order(self):
        with patch.object(app, "logic_gate", AsyncMock(return_value="2 tests failed")):
            self.assertTrue((await app.completion_gates("ui", audit(), {})).startswith("Logic tests blocked"))
        with patch.object(app, "logic_gate", AsyncMock(return_value="")), \
                patch.object(app, "quality_gate", AsyncMock(return_value="Must fix: x")):
            self.assertTrue((await app.completion_gates("ui", audit(), {})).startswith("Quality checks blocked"))

    async def test_real_job_path_fails_the_task_when_it_adds_problems(self):
        outs = iter(["VILLAGE_AUDIT " + json.dumps(audit()),
                     "VILLAGE_AUDIT " + json.dumps(audit([("duplicate_part", "Workspace.Wall")]))])

        async def fake_run(srv, code, timeout=60):
            return "ok", next(outs)

        async def fake_codex(aid, text, depth, model=None):
            return "DONE: built the wall", False
        item = app.board_add("build a wall", "modeler", "planner")
        fakes = dict(engine_of=lambda a: "codex", run_codex=fake_codex, logic_gate=AsyncMock(return_value=""),
                     job_budget=lambda a, e: ({"reserved": 0, "spent": 0}, 0, ""), reserve_helper_job=lambda a: "",
                     wait_for_studio=AsyncMock(), take_slot=AsyncMock(), give_slot=AsyncMock(), exclusive_for=lambda a: [],
                     model_for=lambda *a: "", set_status=AsyncMock(), push_board=AsyncMock(), save_session=lambda: None,
                     kb_packet_for=lambda a, t: "", emit=AsyncMock(), start_recording=lambda a, r: None, finish_run=lambda *a: None)
        with patch.multiple(app, **fakes), patch.object(app.verify, "studio_run", fake_run):
            await app.run_agent("modeler", "[Task x]\nbuild a wall", source="director", task_id=item["id"], depth=1)
        it = next(b for b in app.board if b["id"] == item["id"])
        self.assertEqual(it["status"], "blocked")
        self.assertIn("Quality checks blocked", it["note"])
        app.board.remove(it)
        app.waiting["modeler"] = 0


class AcceptanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.calls = []
        self.item = app.board_add("shop screen", "ui", "planner")
        self.addCleanup(lambda: app.board.remove(self.item) if self.item in app.board else None)
        self.t = {"agent": "ui", "task": "shop screen", "phase": 2, "done_when": ["Shop opens from the HUD on a phone"]}
        for p in (patch.object(app, "push_board", AsyncMock()), patch.object(app, "emit", AsyncMock()),
                  patch.object(app, "log", lambda *a, **k: None), patch.object(app, "plan", {"status": "running"}),
                  patch.dict(app.CONFIG, {"acceptance_checks": True, "fix_rounds": 2})):
            p.start()
            self.addCleanup(p.stop)

    def builder(self, outcomes):
        it = iter(outcomes)

        async def run(aid, text, source="user", task_id=None, depth=0):
            self.calls.append((aid, text))
            status, note = next(it)
            app.board_set(task_id, status, note)
        return run

    def fake_tester(self, answers):
        it = iter(answers)

        async def ask(aid, text, source="user"):
            self.calls.append((aid, text))
            return next(it)
        return ask

    @staticmethod
    def verdict(passed, errors=()):
        return "checked\n```json\n" + json.dumps({"results": [{"check": "Shop opens", "pass": passed, "evidence": "tapped it"}],
                                                   "errors_in_play": list(errors), "verified": True}) + "\n```"

    async def test_quality_failure_goes_back_then_passes(self):
        with patch.object(app, "run_agent", self.builder([("blocked", "Quality checks blocked completion:\nMust fix: x"),
                                                         ("done", "fixed")])), \
                patch.object(app, "ask", self.fake_tester([self.verdict(True)])):
            await app.run_checked_task(self.t, self.item, "[Task]\nshop screen")
        self.assertEqual([c[0] for c in self.calls], ["ui", "ui", "bugtester"])
        self.assertIn("fix this before it counts", self.calls[1][1])
        self.assertIn("Must fix: x", self.calls[1][1])
        self.assertIn("Shop opens from the HUD on a phone", self.calls[2][1])
        self.assertEqual(self.item["status"], "done")

    async def test_failed_checks_retry_twice_then_block(self):
        with patch.object(app, "run_agent", self.builder([("done", "")] * 3)), \
                patch.object(app, "ask", self.fake_tester([self.verdict(False), self.verdict(True, ["Script error in Shop.client"]),
                                                      self.verdict(False)])):
            await app.run_checked_task(self.t, self.item, "ctx")
        self.assertEqual([c[0] for c in self.calls], ["ui", "bugtester", "ui", "bugtester", "ui", "bugtester"])
        self.assertIn("Script error in Shop.client", self.calls[4][1])      # play errors go back too
        self.assertEqual(self.item["status"], "blocked")
        self.assertIn("Still failing after fixes", self.item["note"])

    async def test_unverifiable_doesnt_block_and_other_failures_dont_retry(self):
        unverified = "```json\n" + json.dumps({"results": [], "verified": False}) + "\n```"
        with patch.object(app, "run_agent", self.builder([("done", "built")])), patch.object(app, "ask", self.fake_tester([unverified])):
            await app.run_checked_task(self.t, self.item, "ctx")
        self.assertEqual(self.item["status"], "done")
        self.assertIn("not verified", self.item["note"])
        self.calls.clear()
        with patch.object(app, "run_agent", self.builder([("blocked", "Engine disconnected before reporting a result.")])):
            await app.run_checked_task(self.t, self.item, "ctx")
        self.assertEqual(len(self.calls), 1)                                 # crashes still pause the plan for you

    async def test_tasks_without_done_when_skip_the_tester(self):
        t = dict(self.t, done_when=[])
        with patch.object(app, "run_agent", self.builder([("done", "ok")])), patch.object(app, "ask", self.fake_tester([])):
            await app.run_checked_task(t, self.item, "ctx")
        self.assertEqual([c[0] for c in self.calls], ["ui"])

    async def test_a_checklist_with_missing_checks_is_not_a_pass(self):
        t = dict(self.t, done_when=["opens", "buys"])
        for results in ([], [{"check": "opens", "pass": True}]):
            with patch.object(app, "ask", AsyncMock(return_value="```json\n" + json.dumps({"results": results, "verified": True}) + "\n```")):
                ok, _ = await app.acceptance_check(t, self.item)
            self.assertTrue(ok)
            self.assertFalse(t["_accept"]["verified"])
            self.assertIn("skipped some", self.item["note"])
        self.assertNotIn("checked_by", self.item)
        full = [{"check": c, "pass": True} for c in t["done_when"]]
        with patch.object(app, "ask", AsyncMock(return_value="```json\n" + json.dumps({"results": full, "verified": True}) + "\n```")):
            await app.acceptance_check(t, self.item)
        self.assertEqual(self.item["checked_by"], "bugtester")

    async def test_planner_is_asked_once_for_done_when(self):
        plan = {"summary": "s", "tasks": [{"agent": "ui", "task": "shop", "phase": 1}, {"agent": "scout", "task": "look", "phase": 1}]}
        with patch.object(app, "push_plan", AsyncMock()), patch.object(app, "plan", None), patch.dict(app.plan_nudged, {"on": False}), \
                patch.object(app, "add_quality_gates", lambda tasks: (tasks, [])), patch.dict(app.prefs, {"autopilot": False}):
            first = await app.accept_plan(dict(plan))
            self.assertIn("ui: shop", first["content"][0]["text"])
            self.assertNotIn("scout", first["content"][0]["text"])
            self.assertIsNone(app.plan)
            await app.accept_plan(dict(plan))
            self.assertEqual(app.plan["status"], "pending")

    async def test_ui_is_compared_with_the_mockup_two_rounds_then_buttons(self):
        folder = app.VAULT / "design" / "mockups"
        made = not folder.exists()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "zzshopscreen.png").write_bytes(b"x")
        (folder / "zzshopscreen-draft.png").write_bytes(b"x")
        self.addCleanup(lambda: [f.unlink() for f in folder.glob("zz*")] + ([folder.rmdir()] if made else []))
        t = dict(self.t, agent="ui", task="Build zzshopscreen", done_when=["opens"])
        self.assertEqual(app.task_mockups(t["task"]), ["vault/design/mockups/zzshopscreen.png"])
        asked = []

        async def answers(aid, text, source="user"):
            asked.append(aid)
            if aid == "critic":
                return '```json\n{"tested": true, "match": false, "fixes": ["Buy button: blue -> gold"]}\n```'
            return '```json\n{"results": [{"check": "opens", "pass": true}], "verified": true}\n```'
        q = AsyncMock(return_value="asked")
        with patch.object(app, "run_agent", self.builder([("done", "ok")] * 3)), patch.object(app, "ask", answers), patch.object(app, "ask_user_now", q):
            rep = {}
            await app.run_checked_task(t, self.item, "ctx", rep)
        self.assertEqual((rep["rounds"], rep["outcome"]), (2, "passed"))
        self.assertEqual(asked.count("critic"), 3)
        self.assertIn("Buy button: blue -> gold", self.calls[1][1])
        self.assertEqual(q.await_args.args[2], [app.UI_KEEP, app.UI_AGAIN, app.UI_MOCKUP])
        self.assertFalse(app.SELF_DECIDE.search(q.await_args.args[1]) and not app.BIG_CALLS.search(q.await_args.args[1] + q.await_args.args[3]))
        with patch.object(app, "ask", AsyncMock(return_value="no json")):
            self.assertIsNone(await app.ui_review(t, self.item))    # couldn't compare: never blocks

    async def test_plan_keeps_done_when(self):
        with patch.object(app, "push_plan", AsyncMock()), patch.object(app, "plan", None), \
                patch.object(app, "add_quality_gates", lambda tasks: (tasks, [])), patch.dict(app.prefs, {"autopilot": False}):
            await app.accept_plan({"summary": "shop", "tasks": [
                {"agent": "ui", "task": "shop", "phase": 1, "done_when": ["opens", "", "buys", "a", "b", "c"]},
                {"agent": "scout", "task": "research", "phase": 1}]})
            self.assertEqual(app.plan["tasks"][0]["done_when"], ["opens", "buys", "a", "b"])
            self.assertNotIn("done_when", app.plan["tasks"][1])


if __name__ == "__main__":
    unittest.main()


# ---------- play-mode audit: PlayerGui + ScrollingFrame contents ----------
def _shop(items, canvas_rows, auto="None"):
    """a shop like a script would build at runtime: a centered panel with a scrolling grid of cards"""
    cards = [{"name": f"Card{i}", "class": "Frame", "size": [0, 140, 0, 90], "pos": [0, (i % 3) * 150, 0, (i // 3) * 100]}
             for i in range(items)]
    cards.append({"name": "Buy", "class": "TextButton", "size": [0, 30, 0, 20], "pos": [0, 0, 0, 0]})
    return [{"name": "ShopGui", "ignore_inset": True, "children": [
        {"name": "Panel", "class": "Frame", "size": [0.8, 0, 0.8, 0], "pos": [0.5, 0, 0.5, 0], "anchor": [0.5, 0.5],
         "children": [{"name": "List", "class": "ScrollingFrame", "size": [1, 0, 1, 0], "pos": [0, 0, 0, 0],
                       "canvas": [0, 0, 0, canvas_rows * 100], "auto_canvas": auto, "children": cards}]}]}]


def test_scroll_items_inside_canvas_not_offscreen():
    errs, _ = quality.layout_findings(_shop(15, 5))   # 5 rows of cards on a 500-tall canvas: rows past the phone are fine
    assert errs == []


def test_broken_script_built_shop_is_caught():
    # CanvasSize left at 100 px (so it's just the 300 px frame): rows 4-5 can never be scrolled to
    errs, warns = quality.layout_findings(_shop(15, 1))
    bad = {e["path"].rsplit(".", 1)[-1] for e in errs if e["rule"] == "outside_scroll_canvas"}
    assert bad == {f"Card{i}" for i in range(9, 15)}
    assert all(e["rule"] in quality.BLOCKING for e in errs)
    assert any(w["rule"] == "small_tap_target" for w in warns)


def test_automatic_canvas_and_abs_canvas():
    assert quality.layout_findings(_shop(15, 1, auto="Y"))[0] == []
    g = _shop(15, 1)
    g[0]["children"][0]["children"][0]["abs_canvas"] = [533, 500]   # play mode reports the real canvas
    assert quality.layout_findings(g)[0] == []


def test_offscreen_panel_still_caught():
    g = _shop(1, 1)
    g[0]["children"][0]["pos"] = [1, 0, 0.5, 0]   # pushed off the right edge
    errs, _ = quality.layout_findings(g)
    assert any(e["rule"] == "offscreen_on_phone" for e in errs)


def test_play_script_targets_playergui():
    lua = quality.script({}, play=True)
    assert '"play": true' in lua and "PlayerGui" in lua and "outside_scroll_canvas" in lua
    assert '"play"' not in quality.script({})
