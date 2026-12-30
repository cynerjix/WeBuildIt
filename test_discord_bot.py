"""Discord bot brain (all decisions) + the discord.py button objects. Never connects to Discord."""
import asyncio
import time
import unittest
from unittest.mock import AsyncMock, patch

import discord_bot as D

AGENTS = {"director": {"name": "Director", "emoji": "👑"}, "scripter": {"name": "Scripter", "emoji": "📜"},
          "ui": {"name": "UI Builder", "emoji": "🖼️"}}


def make(owner=42, plan=None, questions=None):
    st = {"plan": plan, "questions": questions or [], "told": [], "approved": [], "back": [], "answered": []}

    async def tell(a, t, w):
        st["told"].append((a, t, w))
        return ""

    async def approve(w):
        st["approved"].append(w)

    async def back(t, w):
        st["back"].append((t, w))

    async def answer(q, c, w):
        st["answered"].append((q["id"], c))
        q["status"] = "answered"
    api = {"agents": lambda: AGENTS, "tell": tell, "status_text": AsyncMock(return_value="all good"),
           "stats_text": AsyncMock(return_value="12 playing"), "plan": lambda: st["plan"], "approve_plan": approve,
           "send_back_plan": back, "question": lambda qid: next((q for q in st["questions"] if q["id"] == qid), None),
           "open_questions": lambda: [q for q in st["questions"] if q.get("status") == "open"], "answer": answer,
           "digest": AsyncMock(return_value={"text": "**📰 Weekly digest**\nall done"}), "recordings": lambda: [],
           "record_file": lambda f, n: f"/rec/{f}/{n}"}
    return D.Brain(api, owner), st


def drain(b):
    out = []
    while not b.out.empty():
        out.append(b.out.get_nowait())
    return out


PLAN = {"id": "P1", "status": "pending", "summary": "Add a coin shop",
        "tasks": [{"agent": "scripter", "task": "coin remotes", "phase": 1}, {"agent": "ui", "task": "shop screen", "phase": 2}]}


class BrainTests(unittest.IsolatedAsyncioTestCase):
    def test_only_the_owner(self):
        b, _ = make(owner=42)
        self.assertTrue(b.allowed(42))
        self.assertFalse(b.allowed(7))
        self.assertIsNone(b.stranger_reply(7, True))            # owner set: strangers get nothing
        nb, _ = make(owner=0)
        self.assertFalse(nb.allowed(42))                         # nobody is obeyed before setup
        self.assertIn("**42**", nb.stranger_reply(42, True))     # ...but you learn your id in a DM
        self.assertIsNone(nb.stranger_reply(42, False))

    def test_routing(self):
        b, _ = make()
        self.assertEqual(b.route("status"), ("cmd", "status", ""))
        self.assertEqual(b.route("/digest"), ("cmd", "digest", ""))
        self.assertEqual(b.route("@scripter add coins"), ("tell", "scripter", "add coins"))
        self.assertEqual(b.route("UI Builder: make the shop bigger"), ("tell", "ui", "make the shop bigger"))
        self.assertEqual(b.route("how's the game going?"), ("tell", "director", "how's the game going?"))
        self.assertEqual(b.route("@bob hi"), ("tell", "director", "@bob hi"))

    async def test_tell_then_reply_when_job_finishes(self):
        b, st = make()
        r = await b.handle_text("scripter: fix the coin saving", "Neo (Discord)")
        self.assertIn("Sent to 📜 Scripter", r[0]["content"])
        self.assertEqual(st["told"], [("scripter", "fix the coin saving", "Neo (Discord)")])
        b.on_run({"agent": "scripter", "task": "fix the coin saving", "status": "ok"}, "Done: saves now use ProfileStore.")
        msgs = drain(b)
        self.assertIn("ProfileStore", msgs[0]["content"])
        self.assertEqual(b.pending, [])

    async def test_long_replies_are_split(self):
        b, _ = make()
        await b.handle_text("hello", "Neo")
        b.on_run({"agent": "director", "task": "hello", "status": "ok"}, "x" * 4500)
        self.assertTrue(all(len(m["content"]) <= D.LIMIT for m in drain(b)))

    async def test_plan_alert_buttons_and_approve(self):
        b, st = make(plan=dict(PLAN))
        b.on_event({"type": "plan", "plan": st["plan"]})
        b.on_event({"type": "plan", "plan": st["plan"]})           # same plan twice: one alert
        msgs = drain(b)
        self.assertEqual(len(msgs), 1)
        self.assertIn("Phase 2", msgs[0]["content"])
        self.assertEqual([x[1] for x in msgs[0]["buttons"]], ["rav:plan:approve:P1", "rav:plan:back:P1"])
        reply, done = await b.handle_click("rav:plan:approve:P1", "Neo")
        self.assertTrue(done)
        self.assertEqual(st["approved"], ["Neo"])
        st["plan"]["status"] = "running"
        reply, _ = await b.handle_click("rav:plan:approve:P1", "Neo")   # an old button can't approve twice
        self.assertIn("isn't waiting", reply)

    async def test_send_back_needs_text(self):
        b, st = make(plan=dict(PLAN))
        self.assertEqual(await b.handle_click("rav:plan:back:P1", "Neo"), ("", False))
        reply, done = await b.handle_click("rav:plan:back:P1", "Neo", value="make the shop smaller")
        self.assertEqual(st["back"], [("make the shop smaller", "Neo")])

    async def test_questions_become_buttons(self):
        q = {"id": "Q1", "agent": "ui", "question": "Blue or green buttons?", "options": ["Blue", "Green"], "status": "open"}
        b, st = make(questions=[q])
        b.on_event({"type": "question"})
        msg = drain(b)[0]
        self.assertEqual([x[0] for x in msg["buttons"]], ["Blue", "Green", "Something else…"])
        await b.handle_click("rav:q:Q1:1", "Neo")
        self.assertEqual(st["answered"], [("Q1", "Green")])
        reply, _ = await b.handle_click("rav:q:Q1:0", "Neo")
        self.assertIn("already answered", reply)

    async def test_failures_are_batched_and_digest_split(self):
        b, _ = make()
        for i in range(3):
            b.on_run({"agent": "scripter", "task": f"t{i}", "task_id": "x", "status": "failed", "error": f"boom {i}"}, "")
        msgs = drain(b)
        self.assertEqual(len(msgs), 1)                              # one ping, not a flood
        b.on_digest({"text": "a" * 3000})
        self.assertEqual(len(drain(b)), 2)

    async def test_commands(self):
        b, _ = make()
        self.assertEqual((await b.command("status"))[0]["content"], "all good")
        self.assertIn("No playtest recordings", (await b.command("recordings"))[0]["content"])
        self.assertIn("no plan", (await b.command("plan"))[0]["content"])


class GlueTests(unittest.IsolatedAsyncioTestCase):
    async def test_buttons_build_real_discord_objects(self):
        import discord
        b, _ = make()
        v = D.make_view(discord, b.plan_message(dict(PLAN)))
        self.assertEqual([i.custom_id for i in v.children], ["rav:plan:approve:P1", "rav:plan:back:P1"])
        self.assertIsNone(D.make_view(discord, {"content": "hi"}))

    async def test_app_wires_bot_only_with_a_token(self):
        import app
        with patch.dict(app.CONFIG, {"discord_bot_token": ""}), patch.object(app, "DISCORD", {"brain": None, "task": None}):
            app.start_discord()
            self.assertIsNone(app.DISCORD["brain"])
        listeners = []
        with patch.dict(app.CONFIG, {"discord_bot_token": "T", "discord_owner_id": "42"}), \
                patch.object(app, "DISCORD", {"brain": None, "task": None}), patch.object(app, "emit_listeners", listeners), \
                patch.object(app, "digest_listeners", []), patch.object(app.discord_bot, "run_discord", AsyncMock()):
            app.start_discord()
            await asyncio.sleep(0)
            self.assertEqual(app.DISCORD["brain"].owner, 42)
            self.assertEqual(len(listeners), 1)


if __name__ == "__main__":
    unittest.main()
