"""Numbered live messages, slow pages, versioned reviews and single installs."""
import asyncio
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, patch

import app
import live
from test_team import TeamCase, URL, act, live as open_ws, local, until


class LogTests(unittest.TestCase):
    def test_what_a_page_missed(self):
        g = live.Log()
        for i in range(5):
            g.add({"type": "board", "i": i})
        g.add({"type": "pos", "id": "x"})
        self.assertEqual([e["i"] for e in g.after(g.epoch, 3)], [3, 4])
        self.assertEqual(g.after(g.epoch, 5), [])
        self.assertIsNone(g.after("another run of the app", 3))
        self.assertIsNone(g.after(g.epoch, 9))
        for i in range(live.KEEP + 5):
            g.add({"type": "board", "i": i})
        self.assertIsNone(g.after(g.epoch, 3))


class SlowPeer(unittest.IsolatedAsyncioTestCase):
    async def test_a_stuck_laptop_does_not_hold_up_the_others(self):
        class Fast:
            got = []
            async def send_json(self, e): self.got.append(e)

        class Stuck:
            async def send_json(self, e): await asyncio.sleep(3600)
        fast, stuck = live.Peer(Fast()), live.Peer(Stuck())
        for i in range(live.FULL * 3):
            fast.push({"type": "board", "i": i}), stuck.push({"type": "board", "i": i})
            if i % 50 == 0:
                await fast.drain()        # the fast one keeps up, the stuck one never does
        await fast.drain()
        self.assertEqual([e["i"] for e in fast.ws.got], list(range(live.FULL * 3)))
        self.assertLessEqual(len(stuck.line), live.FULL + 1)
        self.assertIn({"type": "resync"}, stuck.line)
        fast.stop(), stuck.stop()

    async def test_only_the_last_position_counts(self):
        class W:
            got = []
            async def send_json(self, e): self.got.append(e)
        p = live.Peer(W())
        for i in range(50):
            p.push({"type": "pos", "id": "sam", "pos": i})
        p.push({"type": "pos", "id": "sam", "pos": None})
        await p.drain()
        self.assertEqual(p.ws.got, [{"type": "pos", "id": "sam", "pos": None}])
        p.stop()


class Resume(TeamCase):
    def test_a_page_that_comes_back_gets_what_it_missed_once(self):
        o = self.share()
        s = o.get("/state").json()

        async def three():
            for i in range(3):
                await app.emit({"type": "text", "agent": "planner", "text": f"t{i}"})
        asyncio.run(three())
        ws_url = str(o.base_url).replace("http", "ws", 1) + f"/ws?epoch={s['epoch']}&after={s['seq']}"
        with o.websocket_connect(ws_url) as ws:
            until(ws, "welcome")
            self.assertEqual([until(ws, "text")["text"] for _ in range(3)], ["t0", "t1", "t2"])
        with o.websocket_connect(ws_url.replace(s["epoch"], "old")) as ws:
            self.assertEqual([ws.receive_json()["type"] for _ in range(2)], ["welcome", "resync"])

    def test_missed_messages_are_filtered_for_guests_too(self):
        o = self.share()
        g = self.join(o, "V", "viewer")
        s = g.get("/state").json()

        async def two():
            await app.emit({"type": "prefs", "prefs": {"secret": 1}})
            await app.emit({"type": "text", "agent": "planner", "text": "ok"})
        asyncio.run(two())
        with g.websocket_connect(str(g.base_url).replace("http", "ws", 1) + f"/ws?epoch={s['epoch']}&after={s['seq']}") as ws:
            got = [ws.receive_json() for _ in range(2)]
        self.assertEqual([m["type"] for m in got], ["welcome", "text"])


class Reviews(TeamCase):
    def setUp(self):
        super().setUp()
        self.html, self.lua = app.PREVIEWS / "zz-test.html", app.WORKSPACE / "installers" / "zz-test.lua"
        self.write("v1")

    def tearDown(self):
        self.html.unlink(missing_ok=True), self.lua.unlink(missing_ok=True)
        app.PREVIEW_STATUS.unlink(missing_ok=True)
        app.board[:] = [b for b in app.board if "zz-test" not in b["title"]]
        super().tearDown()

    def write(self, text):
        self.html.write_text(f'<meta name="author" content="ui"><p>{text}</p>')
        self.lua.parent.mkdir(exist_ok=True)
        self.lua.write_text(f"print('{text}')")

    def card(self, c):
        return next(x for x in c.get("/team/state").json()["reviews"] if x["name"] == "zz-test")

    def test_votes_comments_and_a_new_version(self):
        o = self.share()
        r, v = self.join(o, "Jules", "reviewer"), self.join(o, "Vi", "viewer")
        self.assertEqual(self.card(r)["rev"], 1)
        self.assertEqual(act(r, "comment", name="zz-test", rev=1, text="Bigger buttons").status_code, 200)
        self.assertEqual(act(r, "vote", name="zz-test", rev=1, vote="good").status_code, 200)
        for a in ("decide", "install"):
            self.assertEqual(act(r, a, name="zz-test", rev=1, ok=True).status_code, 403)
        self.assertEqual(act(v, "comment", name="zz-test", rev=1, text="x").status_code, 403)
        with patch.object(app, "run_agent", AsyncMock()) as run:
            self.assertEqual(act(o, "decide", name="zz-test", rev=1, ok=True).status_code, 200)
            run.assert_not_called()                                    # approving is not installing
            self.write("v2")
            c = self.card(o)
            self.assertEqual((c["rev"], c["state"], c["votes"]), (2, "review", []))
            self.assertEqual(act(o, "install", name="zz-test", rev=1).status_code, 409)     # the approval was for the old files
            self.assertEqual(act(o, "install", name="zz-test", rev=2).status_code, 409)     # not approved
            self.assertEqual(act(o, "decide", name="zz-test", rev=1, ok=True).status_code, 409)
            run.assert_not_called()
        self.assertEqual(act(r, "comment", name="zz-test", rev=1, text="late").status_code, 200)
        self.assertEqual([(x["rev"], x["text"]) for x in self.card(r)["comments"]], [(1, "Bigger buttons"), (1, "late")])

    def test_two_decisions_at_once_and_one_install(self):
        def done(aid, text, task_id=None, **kw):
            app.board_set(task_id, "done", "ok")
            return "ok"
        with patch.object(app, "run_agent", AsyncMock(side_effect=done)) as run, local() as o:
            o.post("/team/share", json={"name": "Neo", "url": URL})
            self.card(o)
            with ThreadPoolExecutor(6) as ex:
                codes = list(ex.map(lambda i: act(o, "decide", name="zz-test", rev=1, ok=True).status_code, range(6)))
            self.assertEqual(sorted(codes), [200] + [409] * 5)
            with ThreadPoolExecutor(6) as ex:
                codes = list(ex.map(lambda i: act(o, "install", name="zz-test", rev=1).status_code, range(6)))
            self.assertEqual(sorted(codes), [200] + [409] * 5)
            with open_ws(o) as ws:
                until(ws, "welcome")
            self.assertEqual(run.call_count, 1)

    def test_an_install_cut_off_by_a_restart_is_never_repeated_by_itself(self):
        t = app.teamweb.team
        o = self.share()
        self.card(o)
        t.decide("Neo", "preview", "zz-test", 1, True)
        t.install_claim("Neo", "zz-test", 1, app.teamweb.digest_of("zz-test"))
        import team
        t2 = team.Team(t.folder)
        self.assertEqual(t2.review_cards()[0]["install"]["state"], "unsure")
        t2.close()
        self.assertEqual(act(o, "install", name="zz-test", rev=1).status_code, 409)
        self.assertEqual(act(o, "install_reset", name="zz-test", rev=1).status_code, 200)

    def test_autopilot_and_the_old_buttons_cannot_approve_for_the_team(self):
        self.share()
        with patch.object(app, "run_agent", AsyncMock()) as run, patch.dict(app.prefs, {"autopilot": True}):
            self.assertFalse(asyncio.run(app.review_preview_now("zz-test", True, "", "Director")))
            asyncio.run(app.autopilot_review("zz-test"))
            asyncio.run(app.autopilot_review("plan"))
        run.assert_not_called()

    def test_a_preview_page_runs_in_its_own_box(self):
        r = local().get("/files/previews/zz-test.html")
        self.assertIn("sandbox", r.headers["content-security-policy"])
        self.assertNotIn("allow-same-origin", r.headers["content-security-policy"])


if __name__ == "__main__":
    unittest.main()
